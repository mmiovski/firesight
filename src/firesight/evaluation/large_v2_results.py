"""Prediction-only audit of completed fixed-schedule experiments; never fit or tune."""
import copy
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .combined_test import metrics
from .experiment_archive import MODES, assert_equivalent, sha256, validate_history
from .large_diagnostics import curves, grouped_intervals, training_dynamics

COHORTS = ('human_reference', 'pseudo_reference', 'combined_reference')
METRICS = ('n', 'accuracy', 'precision', 'recall', 'f1', 'auroc', 'average_precision',
           'brier', 'ece_10_bins', 'log_loss', 'tn', 'fp', 'fn', 'tp')


def canonical_configuration(config):
    """Remove only declared arm identity/weight and arm-owned output path differences."""
    c = copy.deepcopy(config)
    control = c.pop('controlled_supervision')
    root = control.pop('arm_root')
    control.pop('arm'); control.pop('pseudo_multiplier')
    if c['feature_cache_root'] != root + '/representation_cache':
        raise ValueError('Unexpected cache ownership')
    c['feature_cache_root'] = '<arm>/representation_cache'
    parent = c.get('initialize_from')
    if parent:
        if parent['path'] != root + '/' + parent['mode'] + '/final.pt':
            raise ValueError('Unexpected predecessor ownership')
        parent['path'] = '<arm>/' + parent['mode'] + '/final.pt'
    c['controlled_supervision'] = control
    return c


def join_predictions(test, prediction):
    if (set(prediction.columns) != {'image_key', 'student_probability'}
            or test.image_key.duplicated().any() or prediction.image_key.duplicated().any()
            or set(prediction.image_key) != set(test.image_key)):
        raise ValueError('Predictions must match every unique test image exactly')
    p = prediction.student_probability.to_numpy(float)
    if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise ValueError('Invalid probability')
    return test.merge(prediction, on='image_key', validate='one_to_one')


def score_frame(frame):
    result = metrics(frame, frame.student_probability.to_numpy())
    for name, g in cohort_frames(frame):
        result[name]['average_precision'] = curves(g.label, g.student_probability)[1]
    return result


def cohort_frames(frame):
    return [('human_reference', frame[frame.human_annotation_available]),
            ('pseudo_reference', frame[~frame.human_annotation_available]),
            ('combined_reference', frame)]


def paired_changes(frame, left, right):
    """Count corrections/regressions separately for smoke and absence references."""
    a = frame[left].to_numpy() >= .5; b = frame[right].to_numpy() >= .5
    y = frame.label.to_numpy()
    return {'smoke_corrected': int(((y == 1) & ~a & b).sum()),
            'smoke_regressed': int(((y == 1) & a & ~b).sum()),
            'absence_corrected': int(((y == 0) & a & ~b).sum()),
            'absence_regressed': int(((y == 0) & ~a & b).sum()),
            'unchanged_decisions': int((a == b).sum()), 'n': len(frame)}


def audit_arm(dataset_root, run_root, compact_root, arm, *, require_full_archive=True):
    root = Path(run_root); compact = Path(compact_root)
    frame = pd.read_parquet(Path(dataset_root) / 'samples.parquet')
    test = frame[frame.split.eq('test')].copy()
    dataset_sha = sha256(Path(dataset_root) / 'checksums.json')
    if len(test) != 7928 or int(test.human_annotation_available.sum()) != 667:
        raise ValueError('Approved cohort changed')
    completion = json.loads((root / 'evaluation_complete.json').read_text())
    if completion['status'] != 'COMPLETE' or completion['arm'] != arm:
        raise ValueError('Incomplete evaluation')
    audit = json.loads((compact / 'checkpoint_audit.json').read_text())
    if audit['format'] != 'firesight-dinov2-large-inference-v1' or audit['status'] != 'PASSED' or audit['optimization_performed']:
        raise ValueError('Invalid compact export audit')
    reports = {}; configs = {}; results = {}; history_audits = {}
    for mode in MODES:
        stage = root / mode
        result = json.loads((stage / 'result.json').read_text()); cfg = result['binding']['config']
        if cfg['controlled_supervision']['arm'] != arm or cfg['controlled_supervision']['pseudo_multiplier'] != (1 if arm == 'A' else .5):
            raise ValueError('Unexpected supervision arm')
        from firesight.models.supervision_control import validate_control, weight_plan
        validate_control(cfg)
        planned = weight_plan(frame[frame.split.eq('train')], cfg['controlled_supervision'])
        assert_equivalent(result['supervision'], planned, 'executed supervision')
        assert_equivalent(json.loads((stage / 'supervision.json').read_text()), planned, 'saved supervision')
        if cfg['epochs'] != 20 or cfg['seed'] != 20261113 or cfg['decision_threshold'] != .5:
            raise ValueError('Fixed policy changed')
        if result['binding']['dataset_sha256'] != dataset_sha:
            raise ValueError('Dataset binding mismatch')
        history = json.loads((stage / 'training_history.json').read_text())
        history_audits[mode] = validate_history(history, result)
        diagnostics = json.loads((stage / 'training_diagnostics.json').read_text())
        if len(diagnostics) != 20 or [r['epoch'] for r in diagnostics] != list(range(1, 21)):
            raise ValueError('Incomplete diagnostic history')
        expected_mass = supervision_entropy(frame, arm)
        for epoch in diagnostics:
            for expected in expected_mass:
                actual = [s for s in epoch['strata'] if s['human'] == expected['human'] and s['binary_reference'] == expected['binary_reference']]
                if len(actual) != 1 or actual[0]['n'] != expected['n'] or not np.isclose(actual[0]['weight_sum'], expected['weight_sum'], rtol=1e-6, atol=1e-6):
                    raise ValueError('Actual online supervision exposure differs from declared weights')
        if any(sum(s['n'] for s in r['strata']) != 15945 for r in diagnostics):
            raise ValueError('Incomplete training diagnostic population')
        evidence = audit['models'][mode]
        if ((stage / 'final.pt').exists() and sha256(stage / 'final.pt') != evidence['original_checkpoint_sha256']) or sha256(compact / 'models' / (mode + '.pt')) != evidence['compact_checkpoint_sha256']:
            raise ValueError('Checkpoint export binding mismatch')
        if not evidence['predecessor_frozen_tensors_match'] or evidence['parameter_roundtrip'] != 'BITWISE_IDENTICAL':
            raise ValueError('Missing tensor/lineage verification')
        if require_full_archive:
            for epoch in range(1, 21):
                if not (stage / f'epoch-{epoch:04d}.pt').is_file():
                    raise ValueError('Missing retained epoch checkpoint')
            if sha256(stage / 'epoch-0020.pt') != sha256(stage / 'final.pt'):
                raise ValueError('Final epoch checkpoint changed')
        prediction_path = stage / 'test_predictions.parquet'
        binding = json.loads((stage / 'test_predictions.binding.json').read_text())
        if (binding['mode'] != mode or binding['checkpoint_kind'] != 'fixed_schedule_final'
                or binding['dataset_sha256'] != dataset_sha or binding['prediction_sha256'] != sha256(prediction_path)
                or binding['checkpoint_sha256'] != evidence['original_checkpoint_sha256']
                or binding['epochs_completed'] != 20 or binding['decision_threshold'] != .5
                or binding['no_test_selection'] is not True):
            raise ValueError('Prediction provenance mismatch')
        joined = join_predictions(test, pd.read_parquet(prediction_path)); recomputed = score_frame(joined)
        saved = json.loads((stage / 'combined_test_metrics.json').read_text())
        for key, value in recomputed.items():
            assert_equivalent(saved[key], value, f'{arm}.{mode}.{key}')
        if saved['calibrated_metrics']['status'] != 'UNAVAILABLE' or result['calibration_status'] != 'UNAVAILABLE_UPSTREAM_TEACHER_EXPOSURE':
            raise ValueError('Unreviewed calibration')
        reports[mode] = recomputed; configs[mode] = cfg; results[mode] = result
    return {'status': 'PASSED', 'validation_scope': 'original/epoch checkpoints' if require_full_archive else 'checksum-bound compact/original provenance; epoch files not in public package', 'metrics_reproduced': True, 'checkpoint_and_prediction_bindings_verified': True,
            'histories': history_audits, 'configs': configs, 'results': results}, reports


def compare(dataset_root, runs, output, *, teacher_binding=None):
    """runs maps v1/A/B to preserved run directories; outputs are derived only."""
    out = Path(output); out.mkdir(parents=True, exist_ok=True)
    frame = pd.read_parquet(Path(dataset_root) / 'samples.parquet'); test = frame[frame.split.eq('test')].copy()
    joined = test.copy(); rows = []; group_rows = []; quantiles = []; histories = []; diagnostics = []; gates = []; dynamics = []
    for version, root in runs.items():
        root = Path(root)
        for mode in MODES:
            g = join_predictions(test, pd.read_parquet(root / mode / 'test_predictions.parquet'))
            result = score_frame(g)
            for cohort, subset in cohort_frames(g):
                rows.append({'version': version, 'mode': mode, 'cohort': cohort,
                             **{k: result[cohort].get(k) for k in METRICS}})
                for label, s in subset.groupby('label'):
                    quantiles.append({'version': version, 'mode': mode, 'cohort': cohort, 'label': int(label),
                                      'n': len(s), **{f'p{q:g}': float(s.student_probability.quantile(q)) for q in [0, .1, .25, .5, .75, .9, 1]}})
            for (group, provenance), s in g.groupby(['split_group_id', 'reference_provenance']):
                from firesight.data.autolabel import binary_metrics
                scores = binary_metrics(s.label.to_numpy(), s.student_probability.to_numpy())
                scores['average_precision'] = curves(s.label, s.student_probability)[1]
                group_rows.append({'version': version, 'mode': mode, 'group': group, 'provenance': provenance,
                                   'sequence_ids': '|'.join(sorted(s.sequence_id.dropna().unique())),
                                   **{k: scores.get(k) for k in METRICS}})
            column = version + '_' + mode
            joined = joined.merge(g[['image_key', 'student_probability']].rename(columns={'student_probability': column}), on='image_key', validate='one_to_one')
            history = json.loads((root / mode / 'training_history.json').read_text())
            histories.extend({'version': version, 'mode': mode, **r} for r in history)
            path = root / mode / 'training_diagnostics.json'
            if path.exists():
                for epoch in json.loads(path.read_text()):
                    for s in epoch['strata']:
                        diagnostics.append({'version': version, 'mode': mode, 'epoch': epoch['epoch'],
                                            **{k: v for k, v in s.items() if k != 'probability_quantiles'},
                                            'gradient_clip_fraction': epoch['gradient_clip_fraction'], 'mean_gradient_norm': epoch['mean_gradient_norm']})
                    if epoch['gates']:
                        for modality, values in epoch['gates'].items():
                            gates.append({'version': version, 'mode': mode, 'epoch': epoch['epoch'], 'modality': modality, **values})
        dynamics.extend({'version': version, **r} for r in training_dynamics(root))
    human = joined[joined.human_annotation_available]
    pairs = [(f'{a}_{m}', f'{b}_{m}') for a, b in [('v1', 'A'), ('v1', 'B'), ('A', 'B')] for m in MODES]
    pairs += [(f'{v}_{a}', f'{v}_{b}') for v in runs for a,b in zip(MODES[:-1], MODES[1:])]
    uncertainty = grouped_intervals(human, modes=[v+'_'+m for v in runs for m in MODES], pairs=pairs)
    changes = []
    for left, right in pairs:
        for cohort, s in cohort_frames(joined):
            changes.append({'from': left, 'to': right, 'cohort': cohort, **paired_changes(s, left, right)})
    outputs = {'metrics': rows, 'group_metrics': group_rows, 'probability_quantiles': quantiles,
               'training_history': histories, 'loss_strata': diagnostics, 'gates': gates,
               'training_dynamics': dynamics, 'paired_decisions': changes}
    for name, records in outputs.items():
        pd.DataFrame(records).to_csv(out / (name + '.csv'), index=False, float_format='%.12g')
    (out / 'grouped_uncertainty.json').write_text(json.dumps(uncertainty, indent=2, allow_nan=False)+'\n')
    joined.to_parquet(out / 'joined_test_predictions.parquet', index=False)
    if teacher_binding is not None:
        exposure=teacher_exposure(frame,teacher_binding)
        (out/'teacher_exposure.json').write_text(json.dumps(exposure,indent=2)+'\n')
        historical=[]
        from firesight.data.autolabel import binary_metrics
        for name in ['validation_image_keys','test_image_keys']:
            cohort=human[human.image_key.isin(teacher_binding[name])]
            for version in runs:
                for mode in MODES:
                    p=cohort[version+'_'+mode].to_numpy();scores=binary_metrics(cohort.label.to_numpy(),p);scores['average_precision']=curves(cohort.label,p)[1]
                    historical.append({'version':version,'mode':mode,'historical_partition':name,**{k:scores.get(k) for k in METRICS}})
        pd.DataFrame(historical).to_csv(out/'historical_human_cohorts.csv',index=False)
    return outputs, uncertainty


def supervision_entropy(frame, arm):
    """Irreducible soft-target BCE, not classification error or gradient attribution."""
    train=frame[frame.split.eq('train')]
    q=train.target_probability.to_numpy(float);base=train.sample_weight.to_numpy(float)
    human=train.human_annotation_available.to_numpy(bool)
    if arm not in {'A','B'} or not np.isfinite(q).all() or ((q<0)|(q>1)).any():
        raise ValueError('Invalid supervision inputs')
    entropy=-q*np.log(np.clip(q,1e-300,1))-(1-q)*np.log(np.clip(1-q,1e-300,1))
    w=base*np.where(human,1,1 if arm=='A' else .5);w*=base.sum()/w.sum()
    return [{'version':arm,'human':bool(h),'binary_reference':int(label),'n':len(g),
             'weight_sum':float(w[mask].sum()),'soft_target_entropy_sum':float((w[mask]*entropy[mask]).sum())}
            for (h,label),g in train.groupby(['human_annotation_available','label'])
            for mask in [(human==h)&(train.label.to_numpy()==label)]]


def teacher_exposure(frame, binding):
    """Separate direct fitting overlap, component exposure, and development use."""
    human=frame[frame.split.eq('test') & frame.human_annotation_available]
    groups=set(human.split_group_id);test_groups=set(frame[frame.split.eq('test')].split_group_id)
    output={'current_human_test_n':len(human),'partitions':{},'test_used_for_selection':binding['test_used_for_selection']}
    for name in ['teacher_train_image_keys','validation_image_keys','test_image_keys']:
        keys=set(binding[name]);source=frame[frame.image_key.isin(keys)]
        output['partitions'][name]={'n':len(keys),'current_human_test_exact_image_overlap':int(human.image_key.isin(keys).sum()),
                                   'current_human_test_component_overlap':sorted(set(source.split_group_id)&groups),
                                   'current_all_test_component_member_overlap_n':int(source.split_group_id.isin(test_groups).sum()),
                                   'student_partitions':{str(k):int(v) for k,v in source.groupby('split').size().items()}}
    return output

"""Planning estimates from short smoke measurements, never scientific performance."""
import math


def estimate_training(result, counts, epochs=20):
    """Count cold validation setup once per epoch, not once per validation frame.

    Validation's steady-state throughput was not measured. Use training throughput
    as an explicit planning assumption, plus the entire observed cold probe time.
    A 30-minute minimum reservation leaves room for storage and scheduler variance.
    """
    rate = float(result['samples_per_second'])
    if not math.isfinite(rate) or rate <= 0 or epochs < 1:
        raise ValueError('Invalid throughput or epoch count')
    ntrain, nval = int(counts['train']['samples']), int(counts['validation']['samples'])
    probe_seconds = float(result['validation_probe_seconds'])
    load_seconds = float(result['model_load_seconds'])
    if min(ntrain, nval, probe_seconds, load_seconds) < 0:
        raise ValueError('Invalid workload or duration')
    seconds = epochs * ((ntrain + nval) / rate + probe_seconds) + load_seconds + 60
    upper = max(seconds * 3, 1800.)
    return {
        'mode': result['mode'], 'epochs': epochs,
        'training_samples': ntrain, 'validation_samples': nval,
        'batch_size_measured': result['batch_size'],
        'measured_training_samples_per_s': rate,
        'point_estimate_GPU_hours': seconds / 3600,
        'planning_range_GPU_hours': [seconds * 1.5 / 3600, upper / 3600],
        'suggested_wall_minutes': math.ceil(upper / 60),
        'measured_peak_GPU_bytes': result['peak_allocated_GPU_bytes'],
        'assumptions': [
            'Five warm-cache training steps; throughput is not a full-epoch measurement.',
            'Validation steady-state rate assumed equal to measured training rate.',
            'Entire cold validation probe duration charged once per epoch as overhead.',
            'Additional 60 seconds per run; no larger batch or other GPU extrapolation.',
            'Planning range is an allowance, not a confidence interval or guarantee.',
        ],
    }

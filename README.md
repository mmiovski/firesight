# FireSight

Spatiotemporal multimodal wildfire early detection, developed locally with Python 3.11. Future large-scale processing and GPU training will run on Delta using Slurm.

## Layout

- `configs/data.yaml`: configurable data locations.
- `data/{raw,interim,processed}/`: local datasets, excluded from Git.
- `src/firesight/{data,models,evaluation}/`: Python package areas.
- `scripts/`, `tests/`, `reports/data_audit/`: utilities, checks, and generated audits.

## Setup

The initialized checkout includes a ready-to-use `.venv` and a project-local Python 3.11 in `.python/`, both ignored by Git. Activate it with `source .venv/bin/activate`.

To recreate the environment on a machine with Python 3.11:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
```

Edit `configs/data.yaml` for each environment. Its root is relative to the repository unless absolute; stage paths are relative to that root. No paths are embedded in Python code. No environment variables or credentials are required yet; `.env.example` is a placeholder for future local settings.

## Milestones

1. **Repository setup:** package, environment, configuration, and smoke test (complete).
2. **Data gathering and validation:** initial FIgLib sample audit; full acquisition remains pending.
3. **Multimodal data alignment:** align sources across space and time.

## FIgLib initial sample

With the environment active, run:

```sh
python scripts/figlib_sample.py
python scripts/figlib_sample.py --offline
mkdir -p .cache
python -m pytest --basetemp=.cache/pytest
```

`configs/data.yaml` selects sequences, target offsets, request timing, and storage limits. This sample command caps acquisition at 500 MB and 200 JPEGs, uses serial requests at least one second apart, and checks existing image hashes and decoding before reuse. Cached HTML is pinned unless `--refresh` is supplied; `--offline` reproduces metadata without HTTP.

Images are in `data/raw/figlib/`; index snapshots, inventory, manifest, sequence inspections, and run summary are in `data/interim/figlib/`. Both are ignored by Git. Read `reports/data_audit/figlib_initial.md` for findings and usage terms. Offsets are not verified smoke labels. No weather/alignment processing, modeling frameworks, cluster connections, or Slurm scripts are included.


## Acquisition feasibility inventory

```sh
python scripts/figlib_inventory.py
python scripts/figlib_inventory.py --offline
python scripts/figlib_group_events.py
```

The inventory command collects serial, cached HTML listings and archive HEAD metadata; it does not download archive bodies. Metadata is stored in `data/interim/figlib/feasibility/` (ignored). Group IDs are provisional, preserve each camera's reference times, and keep ambiguous relationships explicit. Guard components identify possible leakage risks for future review; no dataset splits are assigned. See `reports/data_audit/acquisition_feasibility.md` for source availability, storage estimates, negative-footage probes, Synoptic limitations, and the proposed Delta strategy. No full acquisition or cluster connection is started by these commands.


## Feasibility resolution (Task 2.5)

```sh
python scripts/figlib_feasibility.py
python scripts/hpwren_negative_pilot.py --offline
```

`configs/feasibility.yaml` records reviewed eligibility decisions, public sources, camera-history caveats, and the pinned pilot selection. The first command reuses the existing frozen inventories without HTTP. The second verifies the cached pilot and reproduces metadata; omit `--offline` only to acquire missing pilot files within a persistent 100 MB transfer budget. Generated manifests and review images are under ignored `data/interim/figlib/resolution/`; JPEGs are under ignored `data/raw/hpwren_pilot/`. No fire or fire-free labels are certified. See `reports/data_audit/data_feasibility_resolution.md` for the assessment and remaining prerequisites. Synoptic approval and credentials remain pending; these utilities never call weather APIs.

## Incident resolution (Task 2.6)

```sh
python scripts/collect_incident_records.py --offline
python scripts/incident_review_images.py --offline
python scripts/resolve_incidents.py
python scripts/finalize_incident_resolution.py
```

These commands reproduce the audit from cached sources. `configs/incident_resolution.yaml` records provisional decisions separately from Task 2.5. Outputs are under ignored `data/interim/figlib/incident_resolution_v1/`; new JPEGs are under ignored `data/raw/incident_resolution_v1/`. Without `--offline`, acquisition shares a persistent 100 MB task budget. Never reset its ledger to resume acquisition. Statewide temporal matches and publisher offsets do not supply verified incident identities or smoke labels. See `reports/data_audit/incident_resolution.md` for results, anomaly holds and the manual review queue.

## Delta preparation (Task 3)

`configs/delta.yaml` keeps raw/processed data on HDD and canonical intermediate manifests under the project results directory; local defaults remain in `configs/data.yaml`. The Delta `.venv` entry point links to an HDD environment to avoid heavy home-filesystem package I/O; use `.venv/bin/python` directly after setup succeeds.

```sh
.venv/bin/python scripts/figlib_archive_probe.py --config configs/delta.yaml --seed-only
.venv/bin/python scripts/figlib_archive_probe.py --config configs/delta.yaml
```

The first command checkpoints one MiB; the second resumes the single configured archive, verifies gzip/tar and three JPEGs, and creates a verified receipt. The persistent transfer cap is 200 MB. Existing verified archives are hashed and reused; conflicting or uncheckpointed files require inspection. This probe does not acquire the collection. See `reports/data_audit/delta_preparation.md` for measured results and remaining prerequisites.

## Batched FIgLib acquisition (Task 4)

```sh
.venv/bin/python scripts/figlib_acquire.py plan
.venv/bin/python scripts/figlib_acquire.py status
```

`configs/acquisition.yaml` separates the ignored ledger, Mac staging and Delta data/receipt paths. The official Globus CLI is isolated in `.cache/globus-cli/` and uses the `firesight` login profile. The first manual batch and one automated two-archive validation batch are verified; full acquisition awaits review.

`automate` requires a persistent run ID and explicit batch limit. It checks disk/shared quotas, stages bounded batches, validates the exact CLI request, persists submission/task IDs, monitors Globus, independently verifies Delta and removes only freshly verified staging files and their hard links. Receipt imports alone never authorize cleanup. Restart with identical arguments; completed runs do no further work. Runs stop at verified inventory exhaustion or their batch limit and report any remaining unverified scope. Production checks retain SHA-256/gzip/tar safeguards while deferring JPEG decoding to later processing; verification has bounded remote/client deadlines. Defaults are 1.5 GB batches and a 2 GB transfer budget. Unresolved Resort imagery remains in raw scope with its scientific quarantine and eligibility holds preserved; the empty placeholder remains excluded.

See `reports/data_audit/figlib_full_acquisition.md` for measured results, safe replay commands, authentication and recovery requirements. Delta is temporary: export and verify required artifacts elsewhere before separately authorized final cleanup.

`python scripts/figlib_acquire_run.py` is the authorized full-run entry point. It uses the same restartable batch engine, records progress in `.cache/task4_full_launch/`, stops safely on blockers and updates the audit after complete-scope reconciliation. Keep the Mac available and Globus Connect Personal running.


Task 5 source-access pilots are configured in `configs/auxiliary.yaml`; install optional support with `pip install -e '.[dev,auxiliary]'`. See [remaining data sources](reports/data_audit/remaining_data_sources.md) for bounded commands, observed coverage and limitations. CDS credentials belong only in the private user configuration, never in this repository. Candidate negatives, weather, camera history and terrain/land cover remain separate; no final training alignment is created.

Completed DINOv2-Large study: [measured results](reports/experiments/dinov2_large_results.md) · [versioned data, inference weights and reproduction guide](experiments/dinov2_large/v1/README.md).

Completed controlled-supervision Large v2 study: [v1/A/B comparison](reports/experiments/dinov2_large_v2_results.md) · [verified artifacts and reproduction](experiments/dinov2_large/v2/README.md).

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
2. **Data gathering and validation:** acquire datasets and audit quality and coverage.
3. **Multimodal data alignment:** align sources across space and time.

Milestone 1 includes no datasets, acquisition/alignment pipelines, modeling frameworks, cluster connections, or Slurm scripts.

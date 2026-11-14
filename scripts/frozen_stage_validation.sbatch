#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4-interactive,gpuA100x4-interactive
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=00:20:00
#SBATCH --job-name=firesight-freeze-checks
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/multimodal/v4_frozen_revision/checks-%j.log
set -euo pipefail
cd /u/mmiovski/firesight
export PYTHONPATH=/u/mmiovski/firesight/src
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
export FIRESIGHT_PREPARATION_ONLY=1 CUDA_VISIBLE_DEVICES=""
META=/projects/bidb/mmiovski/firesight/manifests/multimodal/v4_frozen_revision
WORK=/work/nvme/bidb/mmiovski/firesight/frozen-validation-$SLURM_JOB_ID
mkdir -p "$WORK/tmp"
export TMPDIR="$WORK/tmp"
.venv/bin/python scripts/snapshot_task9_weights.py --output "$META/weights-before-$SLURM_JOB_ID.json"
.venv/bin/python -m pytest -q > "$META/project-tests-$SLURM_JOB_ID.log" 2>&1
.venv/bin/python - <<'PY'
import json,hashlib
from pathlib import Path
from firesight.data.model_dataset import verify_artifact
root=Path('/work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split')
assert hashlib.sha256((root/'checksums.json').read_bytes()).hexdigest()=='80bb0df38a52850885ef0d379f4b04a963757d41a407db857e35786da7d9d202'
print('Approved dataset unchanged:',json.dumps(verify_artifact(root)))
PY
module load pytorch-conda/2.8
export FIRESIGHT_PREPARATION_ONLY=1 CUDA_VISIBLE_DEVICES=""
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python -m pytest -q \
 tests/test_fixed_schedule_torch.py tests/test_fixed_schedule.py tests/test_training_models.py tests/test_model_dataset.py \
 > "$META/cpu-fixture-tests-$SLURM_JOB_ID.log" 2>&1
.venv/bin/python scripts/snapshot_task9_weights.py --output "$META/weights-after-$SLURM_JOB_ID.json" --compare "$META/weights-before-$SLURM_JOB_ID.json"

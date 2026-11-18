#!/bin/bash
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4,gpuA100x4
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=02:00:00
#SBATCH --job-name=firesight-v4-final-evaluation
#SBATCH --output=/work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/logs/%x-%j.out
#SBATCH --error=/work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/logs/%x-%j.err
set -euo pipefail
unset FIRESIGHT_PREPARATION_ONLY
export PYTHONDONTWRITEBYTECODE=1
cd /u/mmiovski/firesight/.cache/training_releases/18ff39b35d90afa620e2e68b40da1ec9bba6c8b8
module load pytorch-conda/2.8
export PYTHONPATH=/u/mmiovski/firesight/.cache/training_releases/18ff39b35d90afa620e2e68b40da1ec9bba6c8b8/src
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 XFORMERS_DISABLED=1
/u/mmiovski/firesight/.venv/bin/python /projects/bidb/mmiovski/firesight/manifests/training/two_split_frozen_v1/verify_release.py
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/predict_final_checkpoint.py --config configs/ablations/two_split/image.yaml --checkpoint /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image/final.pt --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image/test_predictions.parquet --authorize-inference
/u/mmiovski/firesight/.venv/bin/python scripts/evaluate_combined_test.py --dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split --predictions /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image/test_predictions.parquet --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image/combined_test_metrics.json
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/predict_final_checkpoint.py --config configs/ablations/two_split/image_lora.yaml --checkpoint /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image_lora/final.pt --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image_lora/test_predictions.parquet --authorize-inference
/u/mmiovski/firesight/.venv/bin/python scripts/evaluate_combined_test.py --dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split --predictions /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image_lora/test_predictions.parquet --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/image_lora/combined_test_metrics.json
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/predict_final_checkpoint.py --config configs/ablations/two_split/temporal_lora.yaml --checkpoint /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/temporal_lora/final.pt --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/temporal_lora/test_predictions.parquet --authorize-inference
/u/mmiovski/firesight/.venv/bin/python scripts/evaluate_combined_test.py --dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split --predictions /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/temporal_lora/test_predictions.parquet --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/temporal_lora/combined_test_metrics.json
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python scripts/predict_final_checkpoint.py --config configs/ablations/two_split/full_lora_gate.yaml --checkpoint /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/full_lora_gate/final.pt --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/full_lora_gate/test_predictions.parquet --authorize-inference
/u/mmiovski/firesight/.venv/bin/python scripts/evaluate_combined_test.py --dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split --predictions /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/full_lora_gate/test_predictions.parquet --output /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/full_lora_gate/combined_test_metrics.json

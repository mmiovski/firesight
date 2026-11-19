#!/bin/bash
#SBATCH --job-name=firesight-diagnostic-inference
#SBATCH --account=bidb-delta-gpu
#SBATCH --partition=gpuA40x4-interactive,gpuA100x4-interactive
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --gpus-per-node=1
#SBATCH --mem=16G
#SBATCH --time=00:15:00
#SBATCH --output=/projects/bidb/mmiovski/firesight/manifests/diagnostics/large_v1_20261118/probe-%j.log
set -euo pipefail
module load pytorch-conda/2.8
/work/hdd/bidb/mmiovski/firesight/environments/training-task9/bin/python /projects/bidb/mmiovski/firesight/manifests/diagnostics/large_v1_20261118/probe_large_fusion.py \
 --dataset /work/hdd/bidb/mmiovski/firesight/processed/multimodal/v4_two_split \
 --models /projects/bidb/mmiovski/firesight/manifests/exports/dinov2_large/v1_18ff39b_20261118/generated/models \
 --cache /work/hdd/bidb/mmiovski/firesight/experiments/two_split_frozen_v1/representation_cache \
 --output /projects/bidb/mmiovski/firesight/manifests/diagnostics/large_v1_20261118/cached_probe

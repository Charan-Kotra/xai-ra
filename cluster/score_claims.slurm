#!/bin/bash
#SBATCH --job-name=xaira-score
#SBATCH --partition=defq
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x-%j.out
# Extract sentences from the PDFs, then link each claim in claims/ to its evidence and compute risk scores.
# Submit from the xai-ra folder:  sbatch cluster/score_claims.slurm
set -e
source ~/xai-ra-env/bin/activate
export HF_HOME=~/hf-cache
export HF_HUB_OFFLINE=1
python pipeline/extract_sentences.py --papers papers --out pipeline/out
python pipeline/score_claims.py --backend hf

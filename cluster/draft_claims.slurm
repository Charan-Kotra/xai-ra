#!/bin/bash
#SBATCH --job-name=xaira-draft
#SBATCH --partition=defq
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x-%j.out
# Steps 1-2: extract sentences from the PDFs, then draft claims and seed errors with the LLM.
# Submit from the xai-ra folder:  sbatch cluster/draft_claims.slurm
set -e
source ~/xai-ra-env/bin/activate
export HF_HOME=~/hf-cache
export HF_HUB_OFFLINE=1
nvidia-smi
python pipeline/extract_sentences.py --papers papers --out pipeline/out
python pipeline/draft_claims.py --sentences pipeline/out --out claims

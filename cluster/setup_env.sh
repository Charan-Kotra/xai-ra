#!/bin/bash
# One-time setup on the cluster login node: creates a Python environment for the pipeline.
# Run from the xai-ra folder:  bash cluster/setup_env.sh
set -e
python3 -m venv ~/xai-ra-env
source ~/xai-ra-env/bin/activate
pip install --upgrade pip
pip install -r pipeline/requirements-cluster.txt
python -c "import torch, transformers, sentence_transformers; print('torch', torch.__version__, 'CUDA build:', torch.version.cuda)"
echo "Environment ready at ~/xai-ra-env"

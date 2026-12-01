#!/bin/bash
# Download the three models once, on the login node (compute nodes may not have internet).
# Run from the xai-ra folder:  bash cluster/download_models.sh
set -e
source ~/xai-ra-env/bin/activate
export HF_HOME=~/hf-cache
python - <<'PY'
import json
from huggingface_hub import snapshot_download
models = json.load(open("pipeline/config.json"))["models"]
for name in models.values():
    print("downloading", name)
    snapshot_download(name)
print("done")
PY

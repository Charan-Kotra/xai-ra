#!/bin/bash
# Download the four arXiv papers used in the study into this folder.
# Run from the project folder:  bash papers/download_papers.sh
set -e
cd "$(dirname "$0")"
curl -L -o practice_vasconcelos2023.pdf https://arxiv.org/pdf/2302.07248
curl -L -o paper1_bucinca2021.pdf https://arxiv.org/pdf/2102.09692
curl -L -o paper2_kim2024.pdf https://arxiv.org/pdf/2405.00623
curl -L -o paper3_fok2023.pdf https://arxiv.org/pdf/2305.07722
ls -lh *.pdf

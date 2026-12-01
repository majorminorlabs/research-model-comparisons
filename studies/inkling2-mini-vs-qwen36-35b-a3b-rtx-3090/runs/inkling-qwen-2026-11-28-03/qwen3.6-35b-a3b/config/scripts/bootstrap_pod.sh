#!/usr/bin/env bash
set -euo pipefail

model_name="${1:?usage: bootstrap_pod.sh 'Inkling 2 Mini'| 'Qwen3.6-35B-A3B'}"
repo_dir="${2:-/workspace/experiment}"
cd "$repo_dir"
export PATH="${repo_dir}/.venv/bin:/usr/local/cuda/bin:$PATH"
python3 -m venv "${repo_dir}/.venv"
python3 -m pip install -r requirements-tools.txt
python3 scripts/fetch_artifacts.py --model "$model_name"
bash scripts/build_llama_cpp.sh /workspace/llama.cpp

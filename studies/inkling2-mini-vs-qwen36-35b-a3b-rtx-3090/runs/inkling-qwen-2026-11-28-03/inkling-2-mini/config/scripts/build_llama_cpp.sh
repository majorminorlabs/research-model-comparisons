#!/usr/bin/env bash
set -euo pipefail

repo_dir="${1:-/workspace/llama.cpp}"
lock_file="$(cd "$(dirname "$0")/.." && pwd)/artifacts/huggingface-lock.json"
revision="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["runtime"]["revision"])' "$lock_file")"
if ! command -v nvcc >/dev/null 2>&1 && [[ -x /usr/local/cuda/bin/nvcc ]]; then
  export PATH="/usr/local/cuda/bin:$PATH"
fi
mkdir -p "$(dirname "$repo_dir")"
if [[ ! -d "$repo_dir/.git" ]]; then
  git clone --recursive https://github.com/ggml-org/llama.cpp.git "$repo_dir"
fi
cd "$repo_dir"
git fetch --tags origin
git checkout --detach "$revision"
git submodule update --init --recursive
mkdir -p build-record
{
  echo "revision=$revision"
  git rev-parse HEAD
  git status --short
  nvcc --version
  cmake --version
  c++ --version
  nvidia-smi -q
} > build-record/environment.txt 2>&1
cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON 2>&1 | tee build-record/cmake-configure.log
cmake --build build --config Release --parallel "$(nproc)" 2>&1 | tee build-record/cmake-build.log
build/bin/llama-server --version 2>&1 | tee build-record/llama-server-version.txt
sha256sum build/bin/llama-server | tee build-record/llama-server.sha256
cp "$lock_file" build-record/huggingface-lock.json

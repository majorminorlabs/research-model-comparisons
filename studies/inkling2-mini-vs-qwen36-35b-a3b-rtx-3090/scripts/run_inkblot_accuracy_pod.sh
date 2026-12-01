#!/usr/bin/env bash
set -euo pipefail

ROOT=/workspace/accuracy-rerun
RUN_ID=inkblot-120-accuracy-2026-11-28-01
MODEL_SLUG="${MODEL_SLUG:?set MODEL_SLUG}"
MODEL_NAME="${MODEL_NAME:?set MODEL_NAME}"
RUN_DIR="$ROOT/runs/$RUN_ID/models/$MODEL_SLUG"
mkdir -p "$RUN_DIR" "$RUN_DIR/logs" "$RUN_DIR/environment" "$RUN_DIR/config" "$RUN_DIR/results"
exec > >(tee -a "$RUN_DIR/logs/remote-run.log") 2>&1

export PATH="$ROOT/.venv/bin:/usr/local/cuda/bin:$PATH"
export PYTHONUNBUFFERED=1
export NEUTRAL_PRIVATE_DIR="$RUN_DIR/private"

echo "model=$MODEL_SLUG"
echo "run_id=$RUN_ID"
date -u +%Y-%m-%dT%H:%M:%SZ > "$RUN_DIR/environment/started-at-utc.txt"
nvidia-smi -q > "$RUN_DIR/environment/nvidia-smi.txt"
nvidia-smi --query-gpu=name,uuid,memory.total,driver_version --format=csv > "$RUN_DIR/environment/gpu.csv"
python3 --version > "$RUN_DIR/environment/python.txt" 2>&1
uname -a > "$RUN_DIR/environment/uname.txt"
lscpu > "$RUN_DIR/environment/cpu.txt"
free -h > "$RUN_DIR/environment/memory.txt"
df -h > "$RUN_DIR/environment/disk.txt"
cp "$ROOT/artifacts/huggingface-lock.json" "$RUN_DIR/config/"
cp "$ROOT/run-plan.json" "$RUN_DIR/config/"
cp "$ROOT/suite-source-manifest.json" "$RUN_DIR/config/"
cp -R "$ROOT/suite" "$RUN_DIR/config/suite"

bash "$ROOT/scripts/bootstrap_pod.sh" "$MODEL_NAME" "$ROOT" 2>&1 | tee "$RUN_DIR/logs/bootstrap.log"
LLAMA="/workspace/llama.cpp/build/bin/llama-server"
"$LLAMA" --version > "$RUN_DIR/environment/llama-server-version.txt" 2>&1
sha256sum "$LLAMA" > "$RUN_DIR/environment/llama-server.sha256"
git -C /workspace/llama.cpp rev-parse HEAD > "$RUN_DIR/environment/llama-commit.txt"

case "$MODEL_SLUG" in
  inkling-2-mini) GGUF="$ROOT/artifacts/cache/inkling-2-mini/q4_k_m/Inkling-2-Mini-Q4_K_M.gguf" ;;
  qwen3.6-35b-a3b) GGUF="$ROOT/artifacts/cache/qwen3.6-35b-a3b/q4_k_m/Qwen3.6-35B-A3B-Q4_K_M.gguf" ;;
  *) echo "unknown model slug" >&2; exit 2 ;;
esac
test -s "$GGUF"
sha256sum "$GGUF" > "$RUN_DIR/environment/model.sha256"
stat -c '%n %s bytes' "$GGUF" > "$RUN_DIR/environment/model-size.txt"

CTX=65536
SERVER=("$LLAMA" --model "$GGUF" --ctx-size "$CTX" --n-gpu-layers 99 --threads 32 --threads-batch 32 --parallel 1 --no-cache-prompt --slot-prompt-similarity 0 --no-webui --metrics --perf --verbose --port 8080)
python3 - "$RUN_DIR/config/server-command.json" "$CTX" "$GGUF" "${SERVER[@]}" <<'PY'
import json,sys
out,ctx,model,*argv=sys.argv[1:]
json.dump({'argv':argv,'context_tokens':int(ctx),'model_path':model},open(out,'w'),indent=2)
open(out,'a').write('\n')
PY

"${SERVER[@]}" > "$RUN_DIR/logs/server.log" 2>&1 &
SERVER_PID=$!
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
  date -u +%Y-%m-%dT%H:%M:%SZ > "$RUN_DIR/environment/server-stopped-at-utc.txt"
}
trap cleanup EXIT

ready=0
for _ in $(seq 1 900); do
  if curl -fsS http://127.0.0.1:8080/health >/dev/null 2>&1; then ready=1; break; fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
  sleep 2
done
if [ "$ready" -ne 1 ]; then
  echo "llama-server failed to become healthy" >&2
  exit 10
fi
python3 "$ROOT/scripts/audit_gpu_placement.py" "$RUN_DIR/logs/server.log" > "$RUN_DIR/config/placement-audit.json"
python3 - "$RUN_DIR/config/placement-audit.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
if not d.get('passes_no_cpu_layer_offload',False):
 raise SystemExit('GPU placement audit failed; suite not started')
PY

cd "$ROOT/suite"
python3 -m src.validate > "$RUN_DIR/logs/suite-validation.log" 2>&1
python3 -m src.run_v2 \
  --api http://127.0.0.1:8080/v1 \
  --model base \
  --schedule schedule-base.json \
  --db "$RUN_DIR/results/trials.sqlite" \
  --raw-dir "$RUN_DIR/results/raw" \
  > "$RUN_DIR/logs/suite-runner.log" 2>&1

date -u +%Y-%m-%dT%H:%M:%SZ > "$RUN_DIR/environment/finished-at-utc.txt"
printf '{"status":"complete","model":"%s","context_tokens":%s,"trials_expected":120}\n' "$MODEL_SLUG" "$CTX" > "$RUN_DIR/complete.json"

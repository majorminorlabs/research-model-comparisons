#!/usr/bin/env python3
"""Package the server logs too large for direct Git storage."""
from pathlib import Path
import hashlib
import tarfile

LOGS = [
    "runs/inkling-qwen-2026-11-28-03/inkling-2-mini/q4_k_m-64k/corrected-evaluation-2048/server.log",
    "runs/inkling-qwen-2026-11-28-03/inkling-2-mini/iq3_s-128k/corrected-evaluation-2048/server.log",
    "runs/inkling-qwen-2026-11-28-03/qwen3.6-35b-a3b/q4_k_m-64k/corrected-evaluation-2048/server.log",
    "runs/inkling-qwen-2026-11-28-03/qwen3.6-35b-a3b/iq3_s-128k/corrected-evaluation-2048/server.log",
    "runs/inkblot-120-accuracy-2026-11-28-01/models/qwen3.6-35b-a3b/logs/server.log",
]

missing = [name for name in LOGS if not Path(name).is_file()]
if missing:
    raise SystemExit("A source server log is missing")

archive = Path("runs/large-server-logs.tar.gz")
with tarfile.open(archive, "w:gz", compresslevel=6) as bundle:
    for name in LOGS:
        bundle.add(name, arcname=name, recursive=False)

digest = hashlib.sha256(archive.read_bytes()).hexdigest()
archive.with_suffix(archive.suffix + ".sha256").write_text(
    f"{digest}  {archive.name}\n"
)
print(f"Packaged {len(LOGS)} server logs ({archive.stat().st_size} bytes)")

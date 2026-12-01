#!/usr/bin/env python3
"""Create or verify a recursive SHA-256 manifest for a complete run archive."""
import argparse, hashlib
from pathlib import Path


def digest(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

p=argparse.ArgumentParser(); p.add_argument('directory',type=Path); p.add_argument('--verify',action='store_true'); a=p.parse_args()
root=a.directory.resolve(); manifest=root/'checksums.sha256'
if a.verify:
    if not manifest.exists(): raise SystemExit('checksums.sha256 missing')
    bad=[]
    for line in manifest.read_text().splitlines():
        expected, rel=line.split('  ',1); path=root/rel
        if not path.is_file() or digest(path)!=expected: bad.append(rel)
    actual={str(path.relative_to(root)) for path in root.rglob('*') if path.is_file() and path!=manifest}
    listed={line.split('  ',1)[1] for line in manifest.read_text().splitlines()}
    missing=sorted(actual-listed)
    if bad or missing: raise SystemExit(f'archive mismatch; changed={bad}, unlisted={missing}')
    print(f'Verified {len(listed)} files under {root}')
else:
    files=sorted(path for path in root.rglob('*') if path.is_file() and path!=manifest)
    manifest.write_text(''.join(f'{digest(path)}  {path.relative_to(root)}\n' for path in files))
    print(f'Wrote checksums for {len(files)} files to {manifest}')

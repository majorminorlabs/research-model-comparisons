#!/usr/bin/env python3
"""Audit verbose llama.cpp startup logs for CPU placement of model layers."""
import argparse,json,re
from datetime import datetime,timezone
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('server_log',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
s=a.server_log.read_text(errors='replace')
n=re.findall(r'n_layer\s*=\s*(\d+)',s)
assign=re.findall(r'layer\s+(\d+) assigned to device\s+([^,\s]+)',s)
expected=int(n[0])+1 if n else None
layers={int(i):dev.strip().rstrip(',') for i,dev in assign}
required=set(range(expected)) if expected is not None else set()
missing=sorted(required-set(layers));non_cuda={str(i):dev for i,dev in layers.items() if not dev.startswith('CUDA')}
result={'audited_at_utc':datetime.now(timezone.utc).isoformat(),'server_log':str(a.server_log),'model_layer_count':int(n[0]) if n else None,'expected_layer_indices':expected,'observed_unique_layer_indices':len(layers),'devices':sorted(set(layers.values())),'missing_layer_indices':missing,'non_cuda_layer_assignments':non_cuda,'passes_no_cpu_layer_offload':bool(expected is not None and not missing and not non_cuda)}
out=json.dumps(result,indent=2)+'\n'
if a.output:a.output.write_text(out)
print(out,end='')
if not result['passes_no_cpu_layer_offload']:raise SystemExit(2)

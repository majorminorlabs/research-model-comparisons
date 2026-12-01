#!/usr/bin/env python3
"""Continuously journal RunPod datacenter RTX 3090 availability (read only)."""
import argparse,json,subprocess,time
from datetime import datetime,timezone
from pathlib import Path

def query(args):
 p=subprocess.run(['runpodctl','datacenter','list','-o','json'],capture_output=True,text=True)
 if p.returncode: return {'query_error':'datacenter list failed','exit_code':p.returncode,'stderr':p.stderr[-1000:]}
 try: data=json.loads(p.stdout)
 except Exception: return {'query_error':'invalid datacenter JSON'}
 rows=data if isinstance(data,list) else data.get('datacenters',data.get('data',[]))
 dcs=[]
 for dc in rows:
  gpus=[g for g in dc.get('gpuAvailability',[]) if '3090' in json.dumps(g).lower()]
  dcs.append({'id':dc.get('id'),'name':dc.get('name'),'location':dc.get('location'),'rtx3090':gpus,'status':'listed' if gpus else 'not_listed'})
 gp=subprocess.run(['runpodctl','gpu','list','-o','json'],capture_output=True,text=True)
 try:
  gd=json.loads(gp.stdout); grows=gd if isinstance(gd,list) else gd.get('gpus',gd.get('data',[]))
  sku=next((g for g in grows if '3090' in str(g.get('gpuId','')) or '3090' in str(g.get('displayName',''))),None)
 except Exception: sku=None
 return {'time_utc':datetime.now(timezone.utc).isoformat(),'region_count':len(dcs),'rtx3090_regions':[d for d in dcs if d['rtx3090']],'datacenters':dcs,'global_sku':sku}

p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=Path('runs/preflight/secure-3090-availability.jsonl'));p.add_argument('--interval',type=int,default=60);p.add_argument('--once',action='store_true');a=p.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True)
while True:
 result=query(a)
 with a.output.open('a') as f:f.write(json.dumps(result)+'\n');f.flush()
 print(json.dumps({'time_utc':result.get('time_utc'),'regions':result.get('region_count'),'3090_regions':len(result.get('rtx3090_regions',[])),'error':result.get('query_error')}),flush=True)
 if a.once:break
 time.sleep(a.interval)

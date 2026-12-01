#!/usr/bin/env python3
"""Retry Secure Cloud RTX 3090 placement across every listed datacenter, leaving no singleton pod running."""
import json,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
IMAGE='runpod/pytorch@sha256:3e874356857adfa3e8faa3fd913b65bd127f77a0fe2e489513e7775e1c1e16b1'
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'runs'/'preflight'/'secure-pod-placement.jsonl'

def utc():return datetime.now(timezone.utc).isoformat()
def cli(argv,timeout=120):return subprocess.run(argv,capture_output=True,text=True,timeout=timeout)
def parse_json(s):
 try:return json.loads(s)
 except Exception:return {}
def find_id(x):
 if isinstance(x,dict):
  for k in ('id','podId'):
   if isinstance(x.get(k),str) and len(x[k])>=8:return x[k]
  for v in x.values():
   z=find_id(v)
   if z:return z
 if isinstance(x,list):
  for v in x:
   z=find_id(v)
   if z:return z
 return None
def record(x):
 OUT.parent.mkdir(parents=True,exist_ok=True)
 with OUT.open('a') as f:f.write(json.dumps(x,ensure_ascii=False)+'\n');f.flush()
def main():
 attempt=0
 while True:
  attempt+=1; started=utc()
  d=cli(['runpodctl','datacenter','list','-o','json'])
  dd=parse_json(d.stdout); dcs=dd if isinstance(dd,list) else dd.get('datacenters',dd.get('data',[]))
  ids=[x.get('id') for x in dcs if x.get('id')]
  listed=[]
  for dc in dcs:
   for g in dc.get('gpuAvailability',[]):
    if '3090' in json.dumps(g).lower():listed.append(dc.get('id'))
  gp=cli(['runpodctl','gpu','list','--include-unavailable','-o','json'])
  gd=parse_json(gp.stdout); grows=gd if isinstance(gd,list) else gd.get('gpus',gd.get('data',[]))
  sku=next((g for g in grows if '3090' in str(g.get('gpuId','')) or '3090' in str(g.get('displayName',''))),None)
  regions=ids
  base=['runpodctl','pod','create','--image',IMAGE,'--gpu-id','NVIDIA GeForce RTX 3090','--gpu-count','1','--cloud-type','SECURE','--data-center-ids',','.join(regions),'--container-disk-in-gb','100','--volume-in-gb','0','--ports','22/tcp']
  names=['qwen36-inkling-bench','qwen36-qwen-bench']
  procs=[subprocess.Popen(base+['--name',n,'-o','json'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for n in names]
  results=[]
  for name,proc in zip(names,procs):
   try: out,err=proc.communicate(timeout=120); rc=proc.returncode
   except subprocess.TimeoutExpired:
    proc.kill();out,err=proc.communicate();rc='timeout'
   parsed=parse_json(out);pid=find_id(parsed)
   info={'name':name,'returncode':rc,'pod_id':pid,'result':parsed if isinstance(parsed,dict) else {},'error_summary':None if not err.strip() else err.strip()[-600:]}
   if pid:
    got=cli(['runpodctl','pod','get',pid,'--include-machine','-o','json'])
    info['machine']=parse_json(got.stdout)
   results.append(info)
  allocated=[r for r in results if r.get('pod_id')]
  if len(allocated)==2:
   record({'attempt':attempt,'time_utc':started,'regions_checked':ids,'target_regions':regions,'3090_regions_listed':sorted(set(listed)),'global_secure_rtx3090':sku,'results':results,'decision':'keep_pair'})
   pair={'inkling_pod_id':results[0]['pod_id'],'qwen_pod_id':results[1]['pod_id'],'started_at_utc':utc(),'regions':regions,'image':IMAGE}
   (ROOT/'runs'/'preflight'/'approved-pair.json').write_text(json.dumps(pair,indent=2)+'\n')
   print(json.dumps({'pair_created':True,'pods':[{'name':x['name'],'id':x['pod_id']} for x in results]},flush=True));return
  cleanup=[]
  for r in allocated:
   pid=r['pod_id'];st=cli(['runpodctl','pod','stop',pid],timeout=90);de=cli(['runpodctl','pod','delete',pid],timeout=90)
   cleanup.append({'pod_id':pid,'stop_exit':st.returncode,'delete_exit':de.returncode})
  listresp=cli(['runpodctl','pod','list','-o','json'])
  remaining=[]
  try:
   current=parse_json(listresp.stdout); current=current if isinstance(current,list) else current.get('pods',current.get('data',[]))
   remaining=[x.get('id') for x in current if x.get('id') in [r['pod_id'] for r in allocated]]
  except Exception: remaining=[r['pod_id'] for r in allocated]
  record({'attempt':attempt,'time_utc':started,'regions_checked':ids,'target_regions':regions,'3090_regions_listed':sorted(set(listed)),'global_secure_rtx3090':sku,'results':results,'cleanup':cleanup,'remaining_pods':remaining,'decision':'retry' if not remaining else 'halt_cleanup_failure'})
  if remaining:
   print(json.dumps({'attempt':attempt,'cleanup_failed':True,'remaining_pods':remaining}),flush=True);return
  print(json.dumps({'attempt':attempt,'regions_checked':len(ids),'3090_regions_listed':sorted(set(listed)),'global_stock':(sku or {}).get('stockStatus'),'allocated':len(allocated),'time_utc':utc()}),flush=True)
  time.sleep(60)
if __name__=='__main__':main()

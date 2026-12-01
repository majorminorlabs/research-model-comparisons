#!/usr/bin/env python3
"""Acquire and retain one Secure Cloud RTX 3090 pod for one model test."""
import argparse,json,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
IMAGE='runpod/pytorch@sha256:3e874356857adfa3e8faa3fd913b65bd127f77a0fe2e489513e7775e1c1e16b1'
LOG=ROOT/'runs'/'preflight'/'secure-pod-placement.jsonl'

def utc():return datetime.now(timezone.utc).isoformat()
def cli(argv,timeout=120):return subprocess.run(argv,capture_output=True,text=True,timeout=timeout)
def parse(s):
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
def log(x):
 LOG.parent.mkdir(parents=True,exist_ok=True)
 with LOG.open('a') as f:f.write(json.dumps(x,ensure_ascii=False)+'\n');f.flush()
def main():
 p=argparse.ArgumentParser();p.add_argument('--model',choices=['inkling-2-mini','qwen3.6-35b-a3b'],required=True);a=p.parse_args()
 if a.model=='inkling-2-mini': name='inkling2-mini-bench';outfile=ROOT/'runs'/'preflight'/'inkling-pod.json'
 else:name='qwen3.6-35b-a3b-bench';outfile=ROOT/'runs'/'preflight'/'qwen-pod.json'
 attempt=0
 while True:
  attempt+=1; started=utc()
  d=cli(['runpodctl','datacenter','list','-o','json']);dd=parse(d.stdout);dcs=dd if isinstance(dd,list) else dd.get('datacenters',dd.get('data',[]));ids=[x.get('id') for x in dcs if x.get('id')]
  g=cli(['runpodctl','gpu','list','--include-unavailable','-o','json']);gd=parse(g.stdout);gpus=gd if isinstance(gd,list) else gd.get('gpus',gd.get('data',[]));sku=next((x for x in gpus if '3090' in str(x.get('gpuId','')) or '3090' in str(x.get('displayName',''))),None)
  args=['runpodctl','pod','create','--image',IMAGE,'--gpu-id','NVIDIA GeForce RTX 3090','--gpu-count','1','--cloud-type','SECURE','--data-center-ids',','.join(ids),'--container-disk-in-gb','100','--volume-in-gb','0','--ports','22/tcp','--name',name,'-o','json']
  res=cli(args);obj=parse(res.stdout);pid=find_id(obj)
  result={'time_utc':started,'model':a.model,'attempt':attempt,'regions_checked':ids,'secure_cloud_only':True,'requested_gpu':'NVIDIA GeForce RTX 3090','global_sku':sku,'returncode':res.returncode,'pod_id':pid,'response':obj if isinstance(obj,dict) else {},'error_summary':None if not res.stderr.strip() else res.stderr.strip()[-600:]}
  if pid:
   info=cli(['runpodctl','pod','get',pid,'--include-machine','-o','json']); machine=parse(info.stdout)
   result['machine']=machine
   pod={'pod_id':pid,'name':name,'model':a.model,'cloud_type':'SECURE','gpu':'NVIDIA GeForce RTX 3090','container_disk_gb':100,'volume_gb':0,'image':IMAGE,'create_requested_at_utc':started,'pod_response':obj,'machine':machine}
   outfile.write_text(json.dumps(pod,indent=2)+'\n')
   log({**result,'decision':'keep_single_model_pod'})
   print(json.dumps({'pod_created':True,'model':a.model,'pod_id':pid,'attempt':attempt}),flush=True);return
  log({**result,'decision':'retry'})
  print(json.dumps({'attempt':attempt,'model':a.model,'regions_checked':len(ids),'global_stock':(sku or {}).get('stockStatus'),'pod_created':False,'time_utc':utc()}),flush=True)
  time.sleep(60)
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Run one model's complete allowed matrix on one isolated RTX 3090 pod."""
from __future__ import annotations
import argparse, json, os, signal, subprocess, threading, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MATRIX=[("Q4_K_M",65536),("Q4_K_M",131072),("IQ3_S",131072),("IQ3_S",262144)]
MODELS={"inkling-2-mini":"inkling-2-mini","qwen3.6-35b-a3b":"qwen3.6-35b-a3b"}

def utc(): return datetime.now(timezone.utc).isoformat()
def write(path:Path,obj):
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n")
def sha(path:Path):
    import hashlib
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def capture(cmd):
    try: return subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60).stdout
    except Exception as e: return f"capture_error: {type(e).__name__}: {e}\n"
def get(url):
    try:
        with urllib.request.urlopen(url,timeout=3) as r: return r.status
    except Exception: return None

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--model',choices=MODELS,required=True); p.add_argument('--run-id',required=True)
    p.add_argument('--artifact-root',type=Path,default=ROOT/'artifacts'/'cache')
    p.add_argument('--llama-server',type=Path,required=True); p.add_argument('--startup-timeout',type=int,default=1800)
    p.add_argument('--pod-id',default=''); p.add_argument('--pod-region',default='')
    p.add_argument('--pod-started-at-utc',default=''); p.add_argument('--container-image',default='')
    p.add_argument('--seed',type=int,default=20261128); a=p.parse_args()
    run=ROOT/'runs'/a.run_id/a.model; run.mkdir(parents=True,exist_ok=True)
    model_key=MODELS[a.model]
    lock=json.loads((ROOT/'artifacts'/'huggingface-lock.json').read_text())
    write(run/'config'/'run.json',{'model':a.model,'run_id':a.run_id,'matrix':MATRIX,'seed':a.seed,'started_at_utc':utc(),'llama_server':str(a.llama_server),'llama_server_sha256':sha(a.llama_server)})
    envdir=run/'environment'; envdir.mkdir(parents=True,exist_ok=True)
    write(envdir/'pod.json',{'pod_id':a.pod_id,'secure_cloud_region':a.pod_region,'pod_started_at_utc':a.pod_started_at_utc,'container_image':a.container_image,'captured_at_utc':utc()})
    for rel in ['artifacts/huggingface-lock.json','benchmarks/data-lock.json','benchmarks/frozen/quality-cases.jsonl','benchmarks/frozen/quality-manifest.json','benchmarks/tool-spec.json','benchmarks/tool-cases.jsonl']:
        dest=run/'config'/rel; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes((ROOT/rel).read_bytes())
    import shutil
    shutil.copytree(ROOT/'scripts',run/'config'/'scripts',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for rel in ['requirements-tools.txt','requirements-benchdata.txt']:
        (run/'config'/rel).write_bytes((ROOT/rel).read_bytes())
    (envdir/'nvidia-smi.txt').write_text(capture(['nvidia-smi','-q']))
    (envdir/'gpu-list.csv').write_text(capture(['nvidia-smi','--query-gpu=name,uuid,memory.total,driver_version','--format=csv']))
    (envdir/'python.txt').write_text(capture(['python3','--version']))
    (envdir/'uname.txt').write_text(capture(['uname','-a']))
    (envdir/'cpu.txt').write_text(capture(['lscpu']))
    (envdir/'memory.txt').write_text(capture(['free','-h']))
    (envdir/'disk.txt').write_text(capture(['df','-h']))
    (envdir/'cgroup.txt').write_text(capture(['bash','-lc','for f in /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory/memory.limit_in_bytes /sys/fs/cgroup/memory/memory.usage_in_bytes /sys/fs/cgroup/cpu.max /sys/fs/cgroup/cpu/cpu.cfs_quota_us /sys/fs/cgroup/cpu/cpu.cfs_period_us; do if [ -r "$f" ]; then printf "%s=" "$f"; cat "$f"; fi; done']))
    (envdir/'llama-server-version.txt').write_text(capture([str(a.llama_server),'--version']))
    telemetry_stop=threading.Event()
    def telemetry(path):
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('w') as stream:
            while not telemetry_stop.is_set():
                line=capture(['nvidia-smi','--query-gpu=timestamp,index,uuid,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw','--format=csv,noheader,nounits']).strip()
                try:
                    mem={}
                    for row in Path('/proc/meminfo').read_text().splitlines():
                        key,_,value=row.partition(':')
                        if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'): mem[key]=value.strip()
                    cpu=Path('/proc/stat').read_text().splitlines()[0]
                    load=Path('/proc/loadavg').read_text().strip()
                    cgroup={}
                    for cgroup_path in ('/sys/fs/cgroup/memory.current','/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory/memory.usage_in_bytes','/sys/fs/cgroup/memory/memory.limit_in_bytes','/sys/fs/cgroup/cpu.max','/sys/fs/cgroup/cpu/cpu.cfs_quota_us'):
                        try: cgroup[cgroup_path]=Path(cgroup_path).read_text().strip()
                        except Exception: pass
                except Exception as exc:
                    mem={}; cpu=''; load=f'capture_error:{type(exc).__name__}'; cgroup={}
                stream.write(json.dumps({'time_utc':utc(),'gpu':line,'cpu_stat':cpu,'meminfo':mem,'cgroup':cgroup,'loadavg':load})+'\n'); stream.flush(); telemetry_stop.wait(5)
    for quant,context in MATRIX:
        label=f'{quant.lower()}-{context//1024}k'; artifact_dir=a.artifact_root/model_key/quant.lower()
        candidates=list(artifact_dir.rglob('*.gguf')) if artifact_dir.exists() else []
        if len(candidates)!=1:
            write(run/'failures'/f'{label}.json',{'reason':'expected exactly one GGUF in artifact directory','artifact_dir':str(artifact_dir),'found':[str(x) for x in candidates],'time_utc':utc()}); continue
        model_path=candidates[0]
        locked=next(x for x in lock['artifacts'] if x['model'].lower().replace(' ','-')==model_key and x['quantization']==quant)
        actual_hash=sha(model_path)
        if model_path.stat().st_size!=locked['size_bytes'] or actual_hash!=locked['sha256']:
            write(run/'failures'/f'{label}.json',{'reason':'model artifact integrity mismatch','path':str(model_path),'expected_size':locked['size_bytes'],'actual_size':model_path.stat().st_size,'expected_sha256':locked['sha256'],'actual_sha256':actual_hash,'time_utc':utc()}); continue
        row=run/label; row.mkdir(parents=True,exist_ok=True)
        cmd=[str(a.llama_server),'--model',str(model_path),'--ctx-size',str(context),'--n-gpu-layers','99','--threads','32','--threads-batch','32','--parallel','1','--no-cache-prompt','--slot-prompt-similarity','0','--no-webui','--metrics','--perf','--verbose','--port','8080']
        write(row/'server-command.json',{'argv':cmd,'model_sha256':actual_hash,'context':context,'quant':quant,'started_at_utc':utc()})
        log=(row/'server.log').open('w')
        proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,text=True)
        telemetry_stop.clear(); mon=threading.Thread(target=telemetry,args=(row/'telemetry'/'gpu.jsonl',),daemon=True); mon.start()
        started=time.monotonic(); ready=False
        while time.monotonic()-started<a.startup_timeout:
            if get('http://127.0.0.1:8080/health')==200: ready=True; break
            if proc.poll() is not None: break
            time.sleep(2)
        if not ready:
            write(row/'load-result.json',{'loaded':False,'return_code':proc.poll(),'startup_seconds':time.monotonic()-started,'time_utc':utc()})
        else:
            write(row/'load-result.json',{'loaded':True,'startup_seconds':time.monotonic()-started,'health_status':200,'time_utc':utc()})
            audit_path=row/'placement-audit.json'
            with audit_path.open('w') as audit_out:
                audit_proc=subprocess.run(['python3',str(ROOT/'scripts'/'audit_gpu_placement.py'),str(row/'server.log')],stdout=audit_out,stderr=subprocess.STDOUT,check=False)
            placement_ok=audit_proc.returncode==0
            if not placement_ok:
                write(row/'attempt-status.json',{'status':'invalid_no_measurements','reason':'verbose startup log did not confirm every model layer on CUDA; CPU layer/expert placement is disallowed','time_utc':utc()})
            if placement_ok:
                common=[str(ROOT/'scripts'/'run_speed.py'),'--base-url','http://127.0.0.1:8080','--run-dir',str(row),'--label',label,'--model-id','local-model','--context',str(context),'--seed',str(a.seed)]
                with (row/'speed-runner.log').open('w') as out: subprocess.run(['python3',*common],stdout=out,stderr=subprocess.STDOUT,check=False)
                row_valid=mon.is_alive()
                if not row_valid: write(row/'attempt-status.json',{'status':'invalid_interrupted','reason':'GPU/system telemetry thread exited during speed probe','time_utc':utc()})
                if row_valid and (quant,context) in [("Q4_K_M",65536),("IQ3_S",131072)]:
                    for kind in ('quality','tools'):
                        argv=['python3',str(ROOT/'scripts'/'run_eval.py'),'--base-url','http://127.0.0.1:8080','--run-dir',str(row),'--kind',kind,'--label',label,'--model-id','local-model','--seed',str(a.seed)]
                        with (row/f'{kind}-runner.log').open('w') as out: subprocess.run(argv,stdout=out,stderr=subprocess.STDOUT,check=False)
                        if not mon.is_alive():
                            row_valid=False; write(row/'attempt-status.json',{'status':'invalid_interrupted','reason':f'telemetry thread exited during {kind} probe','time_utc':utc()}); break
        telemetry_stop.set(); mon.join(timeout=10)
        proc.send_signal(signal.SIGTERM)
        try: proc.wait(timeout=60)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        log.close()
        write(row/'server-stop.json',{'return_code':proc.returncode,'stopped_at_utc':utc()})
    write(run/'complete.json',{'finished_at_utc':utc(),'note':'Review each load-result and server.log; a GPU-layer placement anomaly invalidates that attempt but remains retained.'})

if __name__=='__main__': main()

#!/usr/bin/env python3
"""Emergency local watchdog: stop an approved pair before the 12h spend ceiling."""
import json,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PAIR=ROOT/'runs'/'preflight'/'approved-pair.json'
LOG=ROOT/'runs'/'preflight'/'pod-watchdog.jsonl'
CAP=11*3600+50*60  # leave 10 minutes of billing margin below the approved 12h cap

def now():return datetime.now(timezone.utc)
def log(x):
 LOG.parent.mkdir(parents=True,exist_ok=True)
 with LOG.open('a') as f:f.write(json.dumps(x)+'\n');f.flush()
def cli(args):return subprocess.run(['runpodctl',*args],capture_output=True,text=True,timeout=120)
def main():
 while not PAIR.exists():time.sleep(5)
 pair=json.loads(PAIR.read_text()); ids=[pair['inkling_pod_id'],pair['qwen_pod_id']]
 try: started=datetime.fromisoformat(pair['started_at_utc'].replace('Z','+00:00'))
 except Exception:started=now()
 deadline=started.timestamp()+CAP
 while now().timestamp()<deadline:
  log({'time_utc':now().isoformat(),'seconds_remaining':max(0,int(deadline-now().timestamp())),'pod_ids':ids,'action':'monitor'})
  time.sleep(min(60,max(1,int(deadline-now().timestamp()))))
 for pid in ids:
  stopped=cli(['pod','stop',pid])
  log({'time_utc':now().isoformat(),'pod_id':pid,'stop_exit':stopped.returncode,'action':'cap_stop_preserve_for_export'})
 print(json.dumps({'watchdog':'cap reached; pods stopped for export; not deleted','pod_ids':ids}),flush=True)
if __name__=='__main__':main()

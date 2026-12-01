#!/usr/bin/env python3
"""Stop one pod before its 12-hour cap while preserving its files for export."""
import argparse,json,subprocess,time
from datetime import datetime,timezone
from pathlib import Path

def now():return datetime.now(timezone.utc)
def main():
 p=argparse.ArgumentParser();p.add_argument('--pod-record',type=Path,required=True);p.add_argument('--log',type=Path,required=True);p.add_argument('--cap-seconds',type=int,default=11*3600+50*60);a=p.parse_args()
 while not a.pod_record.exists():time.sleep(5)
 pod=json.loads(a.pod_record.read_text());pid=pod['pod_id'];start=datetime.fromisoformat(pod['create_requested_at_utc'].replace('Z','+00:00'));deadline=start.timestamp()+a.cap_seconds
 a.log.parent.mkdir(parents=True,exist_ok=True)
 while now().timestamp()<deadline:
  with a.log.open('a') as f:f.write(json.dumps({'time_utc':now().isoformat(),'pod_id':pid,'seconds_remaining':max(0,int(deadline-now().timestamp())),'action':'monitor'})+'\n')
  time.sleep(min(60,max(1,int(deadline-now().timestamp()))))
 res=subprocess.run(['runpodctl','pod','stop',pid],capture_output=True,text=True,timeout=120)
 with a.log.open('a') as f:f.write(json.dumps({'time_utc':now().isoformat(),'pod_id':pid,'stop_exit':res.returncode,'action':'cap_stop_preserve_for_export'})+'\n')
 print(json.dumps({'pod_id':pid,'watchdog':'cap reached; pod stopped for export, not deleted'}),flush=True)
if __name__=='__main__':main()

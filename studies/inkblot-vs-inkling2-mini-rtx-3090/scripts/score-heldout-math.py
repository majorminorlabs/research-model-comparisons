#!/usr/bin/env python3
import json,re,sys,urllib.request,hashlib
from pathlib import Path
from fractions import Fraction
api=sys.argv[1].rstrip('/')
model=sys.argv[2]
out=Path(sys.argv[3]);out.parent.mkdir(parents=True,exist_ok=True)
rows=[json.loads(x) for x in open('suite/heldout_math.jsonl')]
records=[]
def extract_boxed(text):
    start=text.rfind('\\boxed')
    if start < 0:return None
    left=text.find('{',start)
    if left < 0:return None
    depth=0
    for i in range(left,len(text)):
        if text[i]=='{':depth+=1
        elif text[i]=='}':
            depth-=1
            if depth==0:return text[left+1:i]
    return None
def parse_fraction(value):
    value=value.strip().replace(',','')
    m=re.fullmatch(r'\\(?:dfrac|tfrac|frac)\s*\{\s*(-?\d+)\s*\}\s*\{\s*(-?\d+)\s*\}',value)
    if m:return Fraction(int(m.group(1)),int(m.group(2)))
    m=re.fullmatch(r'([-+]?\d+)\s*/\s*([-+]?\d+)',value)
    if m:return Fraction(int(m.group(1)),int(m.group(2)))
    if re.fullmatch(r'[-+]?\d+',value):return Fraction(int(value),1)
    return None
for row in rows:
    seed=int.from_bytes(hashlib.sha256(row['id'].encode()).digest()[:4], 'big')
    payload={"model":model,"messages":[{"role":"user","content":row['prompt']}],"temperature":0,"top_p":1,"top_k":0,"max_tokens":512,"seed":seed}
    req=urllib.request.Request(api+'/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    try:
        data=json.loads(urllib.request.urlopen(req,timeout=1800).read())
        text=data['choices'][0]['message'].get('content','')
        boxed=extract_boxed(text)
        numbers=re.findall(r'[-+]?\d+(?:\s*/\s*[-+]?\d+)?',text)
        candidate=boxed if boxed is not None else (numbers[-1] if numbers else None)
        try: norm=str(parse_fraction(candidate)) if candidate is not None and parse_fraction(candidate) is not None else None
        except (ValueError,ZeroDivisionError): norm=None
        correct=norm==str(Fraction(int(row['answer']),1))
        records.append({**row,'response':text,'extracted':norm,'correct':correct,'error':None})
    except Exception as e: records.append({**row,'response':None,'extracted':None,'correct':False,'error':repr(e)})
out.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in records))
print(json.dumps({'n':len(records),'correct':sum(x['correct'] for x in records),'unanswered':sum(x['extracted'] is None for x in records),'output':str(out)}))

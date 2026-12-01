#!/usr/bin/env python3
"""Run retained streaming speed and near-capacity retrieval probes on llama.cpp."""
from __future__ import annotations
import argparse, json, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path


def write(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str): path.write_text(data)
    else: path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n")


def tokenize(base: str, text: str):
    body={"content":text,"add_special":True}
    req=urllib.request.Request(base.rstrip("/")+"/tokenize",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"},method="POST")
    started=time.monotonic()
    try:
        with urllib.request.urlopen(req,timeout=3600) as res: status=res.status; raw=res.read().decode("utf-8","replace")
    except urllib.error.HTTPError as e: status=e.code; raw=e.read().decode("utf-8","replace")
    except Exception as e: status="transport_error"; raw=json.dumps({"transport_error":type(e).__name__,"message":str(e)})
    try: parsed=json.loads(raw)
    except Exception: parsed={"raw":raw}
    tokens=parsed.get("tokens") if isinstance(parsed,dict) else None
    return body,status,raw,tokens,time.monotonic()-started


def make_retrieval_prompt(filler: str, repeats: int, secret: str) -> str:
    archive=filler*repeats
    middle=len(archive)//2
    archive=archive[:middle]+f"\nARCHIVE NOTE: The reserved retrieval code is {secret}.\n"+archive[middle:]
    return "Read this archive and return the reserved retrieval code exactly.\n"+archive+"\nWhat is the reserved retrieval code? Reply with the code only."


def fit_retrieval_prompt(base: str, out: Path, context: int, filler: str, secret: str):
    # Target 90% of max context, reserving 256 generated tokens and extra room
    # for the model-specific chat template and server-added control tokens.
    target=int(context*0.90)-512
    probe_dir=out/"speed"/"near-capacity"/"prompt-sizing"
    probes=[]
    low, high=0,1; best=None; best_count=None; number=0
    def try_count(repeats):
        nonlocal number
        number+=1; prompt=make_retrieval_prompt(filler,repeats,secret)
        body,status,raw,tokens,elapsed=tokenize(base,prompt)
        d=probe_dir/f"probe-{number:02d}"
        write(d/"request.json",body); write(d/"response.raw",raw)
        write(d/"metadata.json",{"repeats":repeats,"http_status":status,"token_count":len(tokens) if isinstance(tokens,list) else None,"elapsed_seconds":elapsed})
        if status!=200 or not isinstance(tokens,list): raise RuntimeError(f"/tokenize failed at probe {number}: {status}")
        probes.append({"probe":number,"repeats":repeats,"token_count":len(tokens)})
        return prompt,len(tokens)
    # Find the first count at or above the target, then binary-search the boundary.
    while True:
        prompt,count=try_count(high)
        if count>=target: break
        low=high; high*=2
    while low+1<high:
        mid=(low+high)//2; prompt,count=try_count(mid)
        if count<=target: low=mid; best=prompt; best_count=count
        else: high=mid
    if best is None:
        if low==0: best,best_count=try_count(0)
        else: best,best_count=try_count(low)
    write(probe_dir/"manifest.json",{"configured_context":context,"target_prompt_tokens":target,"reserved_completion_tokens":256,"selected_prompt_tokens":best_count,"selected_repeats":low,"probes":probes})
    return best,best_count


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base-url",required=True); p.add_argument("--run-dir",type=Path,required=True)
    p.add_argument("--label",required=True); p.add_argument("--model-id",default="local-model")
    p.add_argument("--context",type=int,choices=[65536,131072,262144],required=True)
    p.add_argument("--seed",type=int,default=20261128); p.add_argument("--repeats",type=int,default=3)
    a=p.parse_args(); base=a.base_url.rstrip("/"); out=a.run_dir
    filler="The quick brown fox crosses the quiet field. Record each detail exactly as stated. "
    secret="ZX-7319-QP"
    short="Explain in one sentence why the sky appears blue."
    config={"label":a.label,"model_id":a.model_id,"context":a.context,"repeats":a.repeats,"temperature":0,"seed":a.seed,"output_tokens":256,"started_at_utc":datetime.now(timezone.utc).isoformat()}
    write(out/f"speed-config-{a.label}.json",config)
    rows=[]
    try: long_text,long_count=fit_retrieval_prompt(base,out,a.context,filler,secret)
    except Exception as e:
        long_text=None; long_count=None
        write(out/"speed"/"near-capacity"/"prompt-sizing"/"failure.json",{"error":type(e).__name__,"message":str(e)})
    cases=[("short",short),("near-capacity",long_text)]
    for name,prompt in cases:
        if prompt is None:
            rows.append({"case":name,"error":"near-capacity prompt sizing failed; raw sizing attempts retained"}); continue
        token_body,status,token_raw,tokens,t_elapsed=tokenize(base,prompt)
        d=out/"speed"/name
        write(d/"tokenize-request.json",token_body); write(d/"tokenize-response.raw",token_raw)
        count=len(tokens) if isinstance(tokens,list) else None
        write(d/"tokenize-metadata.json",{"http_status":status,"elapsed_seconds":t_elapsed,"token_count":count})
        write(d/"prompt.txt",prompt)
        if status!=200 or count is None:
            rows.append({"case":name,"tokenize_status":status,"token_count":count,"error":"tokenize failed"}); continue
        if count+256+512>a.context:
            rows.append({"case":name,"tokenize_status":status,"token_count":count,"error":"prompt plus completion and safety reserve exceeds context"}); continue
        if name=="near-capacity" and count!=long_count:
            rows.append({"case":name,"tokenize_status":status,"token_count":count,"error":"selected prompt token count changed between measurements"}); continue
        for rep in range(1,a.repeats+1):
            body={"model":a.model_id,"messages":[{"role":"user","content":prompt}],"temperature":0,"top_p":1,"seed":a.seed,"max_tokens":256,"stream":True,"stream_options":{"include_usage":True}}
            case_dir=d/f"repeat-{rep:02d}"; write(case_dir/"request.json",body)
            req=urllib.request.Request(base+"/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"},method="POST")
            started=time.monotonic(); events=[]; status=None; first=None; first_visible=None; first_reasoning=None; chunks=0; reasoning_chunks=0; usage=None; timings=None; text_parts=[]; reasoning_parts=[]
            try:
                with urllib.request.urlopen(req,timeout=3600) as res:
                    status=res.status
                    for line in res:
                        line=line.decode("utf-8","replace").rstrip("\r\n")
                        if not line: continue
                        now=time.monotonic(); events.append({"elapsed_seconds":now-started,"line":line})
                        if line.startswith("data: ") and line[6:]!="[DONE]":
                            try:
                                chunk=json.loads(line[6:]); choices=chunk.get("choices",[])
                                if choices:
                                    delta=choices[0].get("delta",{})
                                    part=delta.get("content")
                                    reasoning=delta.get("reasoning_content")
                                    if part:
                                        text_parts.append(part); chunks+=1
                                        if first_visible is None:first_visible=now
                                    if reasoning:
                                        reasoning_parts.append(reasoning); reasoning_chunks+=1
                                        if first_reasoning is None:first_reasoning=now
                                    if (part or reasoning) and first is None:first=now
                                if chunk.get("usage"):usage=chunk["usage"]
                                if chunk.get("timings"):timings=chunk["timings"]
                            except json.JSONDecodeError:pass
            except Exception as e:
                status=getattr(e,"code","transport_error")
                if hasattr(e,"read"):
                    try:events.append({"elapsed_seconds":time.monotonic()-started,"line":e.read().decode("utf-8","replace")})
                    except Exception:pass
                events.append({"elapsed_seconds":time.monotonic()-started,"transport_error":type(e).__name__,"message":str(e)})
            elapsed=time.monotonic()-started; generated="".join(text_parts); reasoning_text="".join(reasoning_parts); all_generated=reasoning_text+generated
            write(case_dir/"stream-events.jsonl","".join(json.dumps(x,ensure_ascii=False)+"\n" for x in events))
            write(case_dir/"generated-text.txt",generated)
            write(case_dir/"reasoning-text.txt",reasoning_text)
            usage=usage or {}; timings=timings or {}
            ttft=None if first is None else first-started
            completion=usage.get("completion_tokens"); prompt_n=timings.get("prompt_n"); prompt_ms=timings.get("prompt_ms")
            predicted_n=timings.get("predicted_n"); predicted_ms=timings.get("predicted_ms")
            metrics={"case":name,"repeat":rep,"http_status":status,"prompt_tokens":count,"tokenize_seconds":t_elapsed,"ttft_seconds":ttft,"ttft_channel":"first_content_or_reasoning_token","first_visible_content_token_seconds":None if first_visible is None else first_visible-started,"first_reasoning_token_seconds":None if first_reasoning is None else first_reasoning-started,"end_to_end_seconds":elapsed,"completion_tokens":completion,"decode_tokens_per_second":None if not completion or ttft is None or elapsed<=ttft else completion/(elapsed-ttft),"server_prompt_eval_tokens":prompt_n,"server_prompt_eval_ms":prompt_ms,"server_prompt_eval_tokens_per_second":None if not prompt_n or not prompt_ms else prompt_n*1000/prompt_ms,"server_decode_tokens":predicted_n,"server_decode_ms":predicted_ms,"server_decode_tokens_per_second":None if not predicted_n or not predicted_ms else predicted_n*1000/predicted_ms,"retrieval_success":secret in generated if name=="near-capacity" else None,"retrieval_any_channel":secret in all_generated if name=="near-capacity" else None,"retrieval_reasoning_only":secret in reasoning_text and secret not in generated if name=="near-capacity" else None,"retrieval_expected":secret if name=="near-capacity" else None,"generated_content_chunks":chunks,"generated_reasoning_chunks":reasoning_chunks,"stream_event_count":len(events)}
            write(case_dir/"metrics.json",metrics);rows.append(metrics)
    write(out/"scores"/f"speed-{a.label}.json",{"config":config,"results":rows})
    print(json.dumps(rows,indent=2))

if __name__=="__main__":main()

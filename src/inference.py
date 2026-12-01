import csv, hashlib, json, platform, time, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from .dataset import load_statements
from .prompt_builder import build_prompt
from .validation import parse_and_validate, evidence_present

def run(adapter, dataset_path, out_dir, config, prompt_path="prompts/harm_detection_v1.txt", limit=None, dry_run=False, resume=False, run_id=None):
    rows=load_statements(dataset_path)[:limit] if limit else load_statements(dataset_path)
    max_concurrency=int(config.get("max_concurrency",1))
    if max_concurrency < 1: raise ValueError("max_concurrency must be at least 1")
    prompt=Path(prompt_path).read_text(encoding="utf-8"); run_id=run_id or uuid.uuid4().hex
    out=Path(out_dir)/run_id; out.mkdir(parents=True, exist_ok=resume); log=out/"run.jsonl"
    manifest_path=out/"manifest.json"
    if resume and manifest_path.exists():
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["resume_time"]=time.time()
        manifest["experiment_config"]=config
    else:
        manifest={"run_id":run_id,"experiment_config":config,"provider":getattr(adapter,"provider","dry_run"),"model_id":getattr(adapter,"model_id","dry_run"),"prompt_hash":hashlib.sha256(prompt.encode()).hexdigest(),"dataset_hash":hashlib.sha256(Path(dataset_path).read_bytes()).hexdigest(),"python":platform.python_version(),"start_time":time.time()}
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    done=set()
    if resume and log.exists():
        # Keep one successful record per statement and discard failed/invalid
        # attempts before retrying them. This prevents duplicate rows from
        # contaminating evaluation or reporting duplicate-ID warnings.
        valid_by_id={}
        for line in log.read_text(encoding="utf-8").splitlines():
            if not line.strip(): continue
            previous=json.loads(line)
            if previous.get("validation_status")=="valid":
                valid_by_id[previous["statement_id"]]=previous
        with log.open("w",encoding="utf-8") as f:
            for previous in valid_by_id.values(): f.write(json.dumps(previous)+"\n")
        done=set(valid_by_id)
    def infer(row):
        user=build_prompt(row["statement"],prompt_path)
        record={"experiment_id":config.get("experiment_name"),"run_id":run_id,"statement_id":row["statement_id"],"provider":getattr(adapter,"provider","dry_run"),"model_id":getattr(adapter,"model_id","dry_run"),"prompt_version":config.get("prompt_version"),"prompt_hash":manifest["prompt_hash"],"requested_inference_parameters":config,"timestamp":time.time()}
        if dry_run:
            record.update(raw_model_response=None,parsed_prediction=None,validation_status="dry_run",parse_success=None,request_metadata={"prompt_length":len(user)})
            return record
        try:
            response=adapter.generate("",user,config); parsed,ok,errors=parse_and_validate(response.raw_text)
            record.update(raw_model_response=response.raw_text,parsed_prediction=parsed,validation_status="valid" if ok else "invalid",parse_success=ok,validation_errors=errors,latency_ms=response.latency_ms,input_tokens=response.input_tokens,output_tokens=response.output_tokens,finish_reason=response.finish_reason,request_metadata=response.request_metadata)
        except Exception as e: record.update(raw_model_response=None,parsed_prediction=None,validation_status="error",parse_success=False,error=str(e))
        return record

    pending=[row for row in rows if row["statement_id"] not in done]
    with log.open("a",encoding="utf-8") as f, ThreadPoolExecutor(max_workers=max_concurrency) as pool:
        futures=[pool.submit(infer,row) for row in pending]
        for future in as_completed(futures):
            f.write(json.dumps(future.result())+"\n"); f.flush()
    manifest.update(end_time=time.time(), samples=len(rows)); manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return run_id

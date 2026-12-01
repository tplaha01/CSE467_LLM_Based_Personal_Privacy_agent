import argparse
import sys

import yaml
from pathlib import Path
from adapters import create_adapter
from .inference import run
def main():
    ap=argparse.ArgumentParser(description="Run a provider-configured privacy-harm experiment.")
    ap.add_argument("--model",required=True,help="model alias from config/models.yaml")
    ap.add_argument("--limit",type=int,help="run only the first N statements")
    ap.add_argument("--dry-run",action="store_true")
    ap.add_argument("--resume",action="store_true")
    ap.add_argument("--run-id")
    ap.add_argument("--config",default="config/experiment.yaml")
    ap.add_argument("--models",default="config/models.yaml")
    ap.add_argument("--env-file",default=".env",help="dotenv file for provider credentials and endpoints")
    ap.add_argument("--evaluate",action="store_true",help="evaluate this run immediately and write comparable result files")
    a=ap.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv(a.env_file, override=False)
    except ImportError as e:
        raise SystemExit("install project requirements to load --env-file; alternatively export provider variables in the shell") from e
    cfg=yaml.safe_load(Path(a.config).read_text()); models=yaml.safe_load(Path(a.models).read_text())["models"]
    if a.model not in models: raise SystemExit(f"unknown model alias: {a.model}")
    m=models[a.model]; adapter=create_adapter(m["provider"],m["model"])
    # Allow model aliases to carry provider/model-specific generation settings
    # without changing the shared experiment defaults.
    cfg={**cfg, **m.get("inference", {})}
    if not a.dry_run and m["model"].startswith("REPLACE_"): raise SystemExit("configure an exact model ID before live inference")
    if a.resume and not a.run_id: raise SystemExit("--resume requires --run-id for an existing run")
    if a.limit is not None and a.limit < 1: raise SystemExit("--limit must be a positive integer")
    rid=run(adapter,cfg["dataset_path"],cfg["prediction_dir"],cfg,limit=a.limit,dry_run=a.dry_run,resume=a.resume,run_id=a.run_id)
    print(rid)
    if a.evaluate:
        evaluate_args=["src.evaluate","--run",rid,
                       "--dataset",cfg.get("evaluation_dataset_path","data/ground_truth.csv"),
                       "--statements",cfg["dataset_path"],
                       "--predictions-dir",cfg["prediction_dir"],
                       "--result-dir",cfg.get("result_dir","results")]
        if a.limit is not None: evaluate_args.extend(["--limit",str(a.limit)])
        original_argv=sys.argv
        try:
            sys.argv=evaluate_args
            from .evaluate import main as evaluate_main
            evaluate_main()
        finally:
            sys.argv=original_argv
if __name__=="__main__": main()

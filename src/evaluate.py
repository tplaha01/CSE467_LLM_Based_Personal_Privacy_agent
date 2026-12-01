import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from . import HARMS
from .dataset import load_ground_truth
from .error_analysis import write_errors
from .metrics import score
from .validation import evidence_present


def main():
    parser = argparse.ArgumentParser(description="Evaluate one saved, provider-agnostic prediction run.")
    parser.add_argument("--run", required=True)
    parser.add_argument("--dataset", default="data/ground_truth.csv")
    parser.add_argument("--limit", type=int, help="evaluate only the first N ground-truth rows (for smoke runs)")
    parser.add_argument("--statements", default="data/statements.csv", help="inference-only dataset used to check run version")
    parser.add_argument("--predictions-dir", default="predictions")
    parser.add_argument("--result-dir", default="results")
    args = parser.parse_args()

    ground_truth = load_ground_truth(args.dataset)
    if args.limit is not None:
        if args.limit < 1:
            raise SystemExit("--limit must be a positive integer")
        ground_truth = ground_truth[:args.limit]
    truth_by_id = {row["statement_id"]: row for row in ground_truth}
    run_dir = Path(args.predictions_dir) / args.run
    run_file = run_dir / "run.jsonl"
    if not run_file.exists():
        raise SystemExit(f"prediction run not found: {run_file}")

    predictions = {}
    duplicate_ids = []
    run_records = 0
    for line in run_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        run_records += 1
        statement_id = record["statement_id"]
        if statement_id in predictions:
            duplicate_ids.append(statement_id)
        predictions[statement_id] = record

    matched_ids = set(truth_by_id) & set(predictions)
    missing_ids = sorted(set(truth_by_id) - set(predictions))
    extra_ids = sorted(set(predictions) - set(truth_by_id))
    records = []
    for truth in ground_truth:
        prediction = predictions.get(truth["statement_id"], {
            "statement_id": truth["statement_id"],
            "validation_status": "missing",
            "parsed_prediction": None,
        })
        prediction["truth"] = truth
        records.append(prediction)

    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    metrics = score(records)
    dataset_bytes = Path(args.dataset).read_bytes()
    statements_path = Path(args.statements)
    statements_hash = hashlib.sha256(statements_path.read_bytes()).hexdigest() if statements_path.exists() else None
    metrics["dataset"] = {
        "path": args.dataset,
        "sha256": hashlib.sha256(dataset_bytes).hexdigest(),
        "rows": len(ground_truth),
        "inference_statements_path": str(statements_path),
        "inference_statements_sha256": statements_hash,
        "positive_counts": {harm: sum(int(row[harm]) for row in ground_truth) for harm in HARMS},
        "zero_support_harms": [harm for harm in HARMS if not any(int(row[harm]) for row in ground_truth)],
        "opp115_category_counts": dict(sorted(Counter(row.get("opp115_category", "") for row in ground_truth if row.get("opp115_category")).items())),
    }
    metrics["coverage"] = {
        "run_records": run_records,
        "unique_run_statement_ids": len(predictions),
        "matched_records": len(matched_ids),
        "missing_statement_ids": missing_ids,
        "extra_statement_ids": extra_ids,
        "duplicate_statement_ids": sorted(set(duplicate_ids)),
        "run_dataset_hash_matches_current": (manifest.get("dataset_hash") == statements_hash) if manifest.get("dataset_hash") and statements_hash else None,
    }
    first_record = next(iter(predictions.values()), {})
    metrics["run"] = {
        "run_id": args.run,
        "experiment_name": manifest.get("experiment_config", {}).get("experiment_name", first_record.get("experiment_id")),
        "provider": manifest.get("provider", first_record.get("provider")),
        "model_id": manifest.get("model_id", first_record.get("model_id")),
        "prompt_hash": manifest.get("prompt_hash", first_record.get("prompt_hash")),
        "inference_dataset_hash": manifest.get("dataset_hash"),
    }

    output_dir = Path(args.result_dir) / args.run
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    prediction_fields = ["statement_id", *HARMS]
    for harm in HARMS:
        prediction_fields.extend([f"pred_{harm}", f"evidence_{harm}", f"evidence_in_statement_{harm}"])
    with (output_dir / "predictions_with_ground_truth.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=prediction_fields)
        writer.writeheader()
        for record in records:
            prediction = record.get("parsed_prediction") if record.get("validation_status") == "valid" else None
            row = {"statement_id": record["statement_id"], **{harm: record["truth"][harm] for harm in HARMS}}
            for harm in HARMS:
                item = prediction.get(harm, {}) if isinstance(prediction, dict) else {}
                label = item.get("label", "") if isinstance(item, dict) else ""
                quote = item.get("evidence", "") if isinstance(item, dict) else ""
                row[f"pred_{harm}"] = label
                row[f"evidence_{harm}"] = quote or ""
                row[f"evidence_in_statement_{harm}"] = evidence_present(quote, record["truth"].get("statement", "")) if label == 1 else ""
            writer.writerow(row)

    write_errors(records, output_dir / "errors.csv")
    overall_row = {**metrics["run"], **metrics["overall"], **metrics["privacy_evidence"]}
    for name, rows in (("overall_metrics.csv", [overall_row]),
                       ("per_harm_metrics.csv", metrics["per_harm"])):
        with (output_dir / name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    category_rows = []
    category_harm_rows = []
    for category, category_metrics in metrics["by_opp115_category"].items():
        category_rows.append({"opp115_category": category, **category_metrics["overall"], **category_metrics["privacy_evidence"]})
        category_harm_rows.extend({"opp115_category": category, **harm_row} for harm_row in category_metrics["per_harm"])
    for name, rows in (("per_category_metrics.csv", category_rows),
                       ("per_harm_by_category_metrics.csv", category_harm_rows)):
        if rows:
            with (output_dir / name).open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
    print(json.dumps(metrics["overall"], indent=2))


if __name__ == "__main__":
    main()

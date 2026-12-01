import csv

from . import HARMS
from .validation import evidence_present


def write_errors(records, path):
    rows = []
    for record in records:
        if record.get("validation_status") != "valid":
            rows.append({
                "statement_id": record.get("statement_id"), "harm_category": "",
                "error_type": "invalid output", "ground_truth": "", "prediction": "",
                "model_evidence": "", "evidence_in_statement": "",
                "raw_response": record.get("raw_model_response"), "model_id": record.get("model_id"),
            })
            continue
        statement = record["truth"].get("statement", record.get("statement", ""))
        for harm in HARMS:
            truth = int(record["truth"][harm])
            item = record["parsed_prediction"][harm]
            prediction = int(item["label"])
            quote = item.get("evidence")
            quote_match = evidence_present(quote, statement) if prediction else None
            if truth != prediction:
                rows.append({
                    "statement_id": record["statement_id"], "harm_category": harm,
                    "error_type": "false positive" if prediction else "false negative",
                    "ground_truth": truth, "prediction": prediction, "model_evidence": quote or "",
                    "evidence_in_statement": quote_match if quote_match is not None else "",
                    "raw_response": record.get("raw_model_response"), "model_id": record.get("model_id"),
                })
            if prediction and not quote_match:
                rows.append({
                    "statement_id": record["statement_id"], "harm_category": harm,
                    "error_type": "missing evidence" if not quote else "unsupported evidence quote",
                    "ground_truth": truth, "prediction": prediction, "model_evidence": quote or "",
                    "evidence_in_statement": False,
                    "raw_response": record.get("raw_model_response"), "model_id": record.get("model_id"),
                })
    fields = ["statement_id", "harm_category", "error_type", "ground_truth", "prediction",
              "model_evidence", "evidence_in_statement", "raw_response", "model_id"]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

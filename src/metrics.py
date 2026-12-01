from collections import defaultdict

from . import HARMS
from .validation import evidence_present


def _score_records(records):
    totals = {harm: {"TP": 0, "FP": 0, "TN": 0, "FN": 0} for harm in HARMS}
    evidence = {
        harm: {"predicted_positive_count": 0, "quote_match_count": 0,
               "missing_quote_count": 0, "unsupported_quote_count": 0,
               "grounded_true_positive_count": 0}
        for harm in HARMS
    }
    tp_total = pred_total = truth_total = exact = valid_count = 0

    for record in records:
        parsed = record.get("parsed_prediction")
        # Older direct metric callers may omit validation_status. In that case,
        # treat a parsed object as valid; run records must explicitly be valid.
        valid = (record.get("validation_status") == "valid" if "validation_status" in record
                 else isinstance(parsed, dict))
        valid_count += int(valid)
        prediction = parsed if valid and isinstance(parsed, dict) else {}
        truth = record["truth"]
        statement = truth.get("statement", record.get("statement", ""))
        exact_match = True

        for harm in HARMS:
            y = int(truth[harm])
            item = prediction.get(harm, {})
            p = int(item.get("label", 0)) if isinstance(item, dict) and item.get("label") in (0, 1) else 0
            exact_match &= y == p
            outcome = "TP" if y and p else "FP" if p else "FN" if y else "TN"
            totals[harm][outcome] += 1
            tp_total += int(y and p)
            pred_total += p
            truth_total += y

            if p:
                evidence[harm]["predicted_positive_count"] += 1
                quote = item.get("evidence") if isinstance(item, dict) else None
                quote_match = evidence_present(quote, statement)
                if quote is None or not str(quote).strip():
                    evidence[harm]["missing_quote_count"] += 1
                elif quote_match:
                    evidence[harm]["quote_match_count"] += 1
                    if y:
                        evidence[harm]["grounded_true_positive_count"] += 1
                else:
                    evidence[harm]["unsupported_quote_count"] += 1
        exact += int(exact_match)

    per_harm = []
    for harm, counts in totals.items():
        tp, fp, tn, fn = (counts[k] for k in ("TP", "FP", "TN", "FN"))
        support = tp + fn
        negative_support = tn + fp
        predicted_positive = tp + fp
        precision = tp / predicted_positive if predicted_positive else 0
        recall = tp / support if support else 0
        specificity = tn / negative_support if negative_support else 0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
        e = evidence[harm]
        quote_denominator = e["predicted_positive_count"]
        per_harm.append({
            "harm": harm, **counts,
            "precision": precision, "recall": recall, "specificity": specificity,
            "balanced_accuracy": (recall + specificity) / 2,
            "f1": f1, "support": support, "negative_support": negative_support,
            "prevalence": support / len(records) if records else 0,
            "recall_defined": support > 0,
            **e,
            "evidence_quote_match_rate": e["quote_match_count"] / quote_denominator if quote_denominator else 0,
            "evidence_grounded_precision": e["grounded_true_positive_count"] / quote_denominator if quote_denominator else 0,
        })

    macro_precision = sum(row["precision"] for row in per_harm) / len(per_harm)
    macro_recall = sum(row["recall"] for row in per_harm) / len(per_harm)
    macro_f1 = sum(row["f1"] for row in per_harm) / len(per_harm)
    supported = [row for row in per_harm if row["support"] > 0]
    micro_precision = tp_total / pred_total if pred_total else 0
    micro_recall = tp_total / truth_total if truth_total else 0
    evidence_predicted = sum(x["predicted_positive_count"] for x in evidence.values())
    evidence_quotes = sum(x["quote_match_count"] for x in evidence.values())
    evidence_grounded_tp = sum(x["grounded_true_positive_count"] for x in evidence.values())
    return {
        "overall": {
            "samples": len(records),
            "valid_predictions": valid_count,
            "invalid_or_failed_predictions": len(records) - valid_count,
            "valid_prediction_rate": valid_count / len(records) if records else 0,
            "micro_precision": micro_precision,
            "micro_recall": micro_recall,
            "micro_f1": 2 * micro_precision * micro_recall / (micro_precision + micro_recall) if micro_precision + micro_recall else 0,
            "macro_precision": macro_precision,
            "macro_recall": macro_recall,
            "macro_f1": macro_f1,
            "macro_f1_supported_harms": sum(row["f1"] for row in supported) / len(supported) if supported else 0,
            "supported_harm_count": len(supported),
            "exact_match_accuracy": exact / len(records) if records else 0,
            "hamming_loss": sum(x["FP"] + x["FN"] for x in totals.values()) / (len(records) * len(HARMS)) if records else 0,
        },
        "per_harm": per_harm,
        "privacy_evidence": {
            "predicted_positive_labels": evidence_predicted,
            "quotes_present_in_source": evidence_quotes,
            "missing_quotes": sum(x["missing_quote_count"] for x in evidence.values()),
            "unsupported_quotes": sum(x["unsupported_quote_count"] for x in evidence.values()),
            "quote_match_rate": evidence_quotes / evidence_predicted if evidence_predicted else 0,
            "evidence_grounded_precision": evidence_grounded_tp / evidence_predicted if evidence_predicted else 0,
            "grounded_true_positives": evidence_grounded_tp,
            "interpretation": "Quote match is a normalized text-presence check; it does not establish that the quote semantically supports the harm label.",
        },
    }


def score(records):
    """Score a run, including harm-wise, evidence-grounding, and OPP-115 slices."""
    result = _score_records(records)
    grouped = defaultdict(list)
    for record in records:
        category = record.get("truth", {}).get("opp115_category")
        if category:
            grouped[category].append(record)
    result["by_opp115_category"] = {
        category: _score_records(group)
        for category, group in sorted(grouped.items())
    }
    return result

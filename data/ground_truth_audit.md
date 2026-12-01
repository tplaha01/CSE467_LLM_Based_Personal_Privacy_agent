# Ground truth usefulness and evaluation limits

Audited from `final_ground_truth_100.xlsx` (final_ground_truth sheet). The workbook is structurally usable: 100 non-empty statements, 100 unique IDs (`S001`–`S100`), no duplicate statement text, and all seven labels are binary. The converter validates these properties before writing the CSVs.

## Label coverage

| Harm | Positive statements | Prevalence |
|---|---:|---:|
| physical | 0 | 0% |
| economic | 1 | 1% |
| reputational | 3 | 3% |
| psychological | 3 | 3% |
| autonomy | 39 | 39% |
| discrimination | 1 | 1% |
| relationship | 1 | 1% |

This is a usable small pilot set for checking data flow, output validity, and exploratory per-harm behavior. It is not a balanced benchmark for comparing harm detection across categories. Physical recall cannot be measured because there are no positive examples; scores for harms with one to three positive examples are highly sensitive to a single prediction. Aggregate scores will mostly reflect autonomy and negative cases. Report per-harm support and prediction validity with every aggregate score. Treat zero-support precision/recall/F1 as undefined in interpretation even though the current metric serialization represents undefined ratios as zero.

The workbook records 75 annotator disagreements across 49 statements. Final labels are reconciled labels, but disagreement prevalence suggests the taxonomy or annotation rules may need review before using this set for high-confidence model ranking. The workbook's `differences` and `summary` sheets retain the row-level reasons and agreement diagnostics.

## OPP-115 practice coverage

| OPP-115 practice category | Statements |
|---|---:|
| First Party Collection/Use | 20 |
| Third Party Sharing/Collection | 20 |
| Data Retention | 10 |
| Data Security | 10 |
| International and Specific Audiences | 10 |
| User Access, Edit and Deletion | 10 |
| User Choice/Control | 10 |
| Do Not Track | 5 |
| Policy Change | 5 |

The framework reports a separate set of measures for each practice category. Small groups, especially the five-item categories, are descriptive slices and should not be treated as stable estimates.

## Evaluation behavior

Evaluation aligns a run to every row in the selected ground-truth CSV. Missing predictions count as all-negative predictions for label metrics, and are separately reported as missing/invalid so coverage is visible. Extra prediction IDs are listed and excluded. `metrics.json` includes dataset label counts, matched/missing/extra IDs, and valid prediction rate. Always compare runs on the same dataset version and inspect `errors.csv` alongside aggregate scores.

Regenerate the inference-only and labeled CSVs from the workbook with:

```powershell
python scripts/import_ground_truth_xlsx.py
```

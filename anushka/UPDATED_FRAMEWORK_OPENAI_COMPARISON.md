# OpenAI Comparison Using Updated Framework

Framework commit: `f5b36dd` (`Update provider-agnostic OPP-115 evaluation framework`)

The updated framework evaluated the 100-statement OPP-115 dataset with the existing OpenAI API configuration. Both runs used the same prompt, schema, inference dataset, and evaluation dataset.

| Metric | gpt-4o-mini | gpt-4.1 |
|---|---:|---:|
| Run ID | `fd4e6694f7ba444fb0aa8a224f62038c` | `071a6ffea32247aa97a7af9b6f33baf3` |
| Statements | 100 | 100 |
| Valid outputs | 100/100 | 100/100 |
| Micro F1 | 0.4000 | 0.5974 |
| Macro F1 | 0.2088 | 0.2367 |
| Supported-harm Macro F1 | 0.2436 | 0.2761 |
| Exact-match accuracy | 0.6000 | 0.7400 |
| Hamming loss | 0.0686 | 0.0443 |

Both runs had complete coverage, no missing or duplicate statement IDs, matching inference-dataset hashes, and no API/configuration failures. `gpt-4.1` performed better on every reported overall metric.

GPT-5.1 was then run with medium reasoning using the same framework. Its model-specific adapter settings used `max_completion_tokens` and a 2,000-token completion allowance because the default 500-token limit truncated some reasoning responses.

| Metric | gpt-5.1 |
|---|---:|
| Run ID | `b405626a875d4ca7b741a2db51f672e1` |
| Statements | 100 |
| Valid outputs | 100/100 |
| Micro F1 | 0.6234 |
| Macro F1 | 0.5114 |
| Supported-harm Macro F1 | 0.5966 |
| Exact-match accuracy | 0.7400 |
| Hamming loss | 0.0414 |
| Evidence quote-match rate | 0.7241 |
| Evidence-grounded precision | 0.5862 |

## Artifacts

- `predictions/fd4e6694f7ba444fb0aa8a224f62038c/` and `results/fd4e6694f7ba444fb0aa8a224f62038c/` contain the `gpt-4o-mini` run.
- `predictions/071a6ffea32247aa97a7af9b6f33baf3/` and `results/071a6ffea32247aa97a7af9b6f33baf3/` contain the `gpt-4.1` run.
- `predictions/b405626a875d4ca7b741a2db51f672e1/` and `results/b405626a875d4ca7b741a2db51f672e1/` contain the final `gpt-5.1` run.
- The expanded result folders include overall, per-harm, per-category, evidence, coverage, joined-prediction, and error-analysis outputs.

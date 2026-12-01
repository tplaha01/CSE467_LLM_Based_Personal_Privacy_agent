# Privacy Harm Evaluation Framework

This project measures how well different LLMs identify seven privacy harms in privacy-policy statements: `physical`, `economic`, `reputational`, `psychological`, `autonomy`, `discrimination`, and `relationship`.

Every teammate uses the same dataset, taxonomy, prompt, output schema, validation rules, and evaluation code. Only the provider and model ID change. Ground-truth labels are used only during evaluation and are never sent to a model.

## Running Your Assigned Model

### 1. Install Python

Use Python 3.11 or newer.

Windows: install Python from [python.org](https://www.python.org/downloads/windows/) and enable **Add Python to PATH**.

macOS: install Python from [python.org](https://www.python.org/downloads/macos/) or run `brew install python`.

Check it:

```bash
python --version
```

If macOS does not recognize `python`, use `python3` in every command below.

### 2. Clone the repository

```bash
git clone https://github.com/tplaha01/CSE467_LLM_Based_Personal_Privacy_agent.git
cd CSE467_LLM_Based_Personal_Privacy_agent
```

### 3. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If activation is blocked, run this once as your normal user:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 5. Add your API key

Windows:

```powershell
Copy-Item .env.example .env
notepad .env
```

macOS/Linux:

```bash
cp .env.example .env
nano .env
```

Add only the key for your assigned provider. You can also point `--env-file` at an existing provider dotenv file; credentials are read at runtime and are not written into this repository. Never commit or share `.env`.

### 6. Configure your assigned model

Edit `config/models.yaml` and add or edit one model entry. The same experiment and evaluator support multiple providers and models; add a new alias with its provider and exact model ID, and keep the dataset, prompt, schema, and evaluation code fixed for fair comparisons. Optional `inference` values on a model entry override shared generation defaults in `config/experiment.yaml`; use these when providers or models need different token limits, sampling settings, or concurrency. Concurrency defaults to one request at a time; increase it only if the provider allows parallel requests.

```yaml
models:
  openai:
    provider: openai
    model: gpt-4o-mini
  anthropic:
    provider: anthropic
    model: claude-3-5-sonnet-latest
  google:
    provider: google
    model: gemini-1.5-flash
  my_openai:
    provider: openai
    model: gpt-4o-mini
  my_anthropic:
    provider: anthropic
    model: claude-3-5-sonnet-latest
  my_google:
    provider: google
    model: gemini-1.5-flash
  my_gateway:
    provider: openai_compatible
    model: provider/model-id
  my_local:
    provider: local_hf
    model: organization/model-id
  asu_qwen38_27b:
    provider: openai_compatible
    model: qwen38-27b
    inference:
      max_output_tokens: 2000
```

Use the exact model ID supplied by the provider. Do not change Python code, the prompt, or evaluation logic.

| Provider | `provider` value | `.env` variable |
|---|---|---|
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Anthropic | `anthropic` | `ANTHROPIC_API_KEY` |
| Google Gemini | `google` | `GOOGLE_API_KEY` |
| OpenAI-compatible gateway | `openai_compatible` | `OPENAI_API_KEY` or `TOKENROUTER_API_KEY`, plus `OPENAI_COMPATIBLE_BASE_URL` or `OPENAI_BASE_URL` |
| Local Hugging Face | `local_hf` | no API key |

### 7. Run an offline dry run

This constructs prompts without contacting a provider or spending money:

```bash
python -m src.run_experiment --model my_openai --limit 3 --dry-run
```

The command prints a `RUN_ID`. Save it for evaluation.

### 8. Run the experiment

Run a three-statement smoke check first. Inspect its `run.jsonl` for valid structured responses before starting the full dataset:

```bash
python -m src.run_experiment --model my_openai --limit 3
```

Full run with automatic evaluation:

```bash
python -m src.run_experiment --model my_openai --evaluate
```

Replace `my_openai` with your configured model alias. Each run uses independent single-turn requests and stores raw responses. Ground-truth labels are not sent to providers.

For the ASU Sol model alias, run `python -m src.run_experiment --model asu_qwen38_27b --env-file "C:\path\to\Legal AI\.env"`. This reads credentials and the compatible base URL from that file without copying secrets into the project.

Teammates choose their own alias from `config/models.yaml`; the same inference-only data, prompt, output schema, and evaluator are used, and each run receives its own comparable metrics folder under `results/RUN_ID/`. The model's effective inference settings are recorded in the run manifest and prediction rows. Check that valid prediction coverage is high before comparing metric scores.

### 9. Resume an interrupted run

```bash
python -m src.run_experiment --model my_openai --run-id RUN_ID --resume
```

Successfully completed statements are skipped. Invalid or failed records are retried, and successful records are retained once per statement so resumed runs do not create duplicate prediction rows.

### 10. Evaluate the run

```bash
python -m src.evaluate --run RUN_ID
```

The `--evaluate` flag on `src.run_experiment` runs this step automatically. For a smoke subset, add `--limit 3`; the evaluator scores the matching first three ground-truth rows.

Results are written to `results/RUN_ID/`:

- `metrics.json`
- `overall_metrics.csv`
- `per_harm_metrics.csv`
- `per_category_metrics.csv`
- `per_harm_by_category_metrics.csv`
- `predictions_with_ground_truth.csv`
- `errors.csv`

Every evaluation writes `metrics.json`, overall and per-harm CSVs, joined predictions, and an error analysis. Measures include micro/macro precision, recall, and F1; supported-harm macro-F1; exact-match accuracy; Hamming loss; specificity and balanced accuracy per harm; prediction validity; confusion counts; support and prevalence; evidence quote match rate and evidence-grounded precision; and the same measures split by OPP-115 practice category. Quote matching checks whether the quote appears in the statement; it does not establish semantic support. Evaluation aligns predictions against every selected ground-truth row, reports missing, extra, and duplicate IDs, checks the run's inference-data hash against the current `statements.csv`, and treats invalid or missing outputs as all-negative while separately exposing validity and coverage. Review `data/ground_truth_audit.md` before interpreting scores: the current 100-row set has no positive physical examples and only one to three positives for most harms.

## Testing

After installing requirements:

```bash
python -m pytest tests -q
```

Tests are offline and do not require API keys or paid API calls.

## Output and reproducibility

Each run is stored under `predictions/RUN_ID/` with raw responses, parsed predictions, validation status, provider and exact model ID, inference parameters, latency, token counts when available, prompt/taxonomy/dataset hashes, and a manifest.

Do not manually correct predictions. Failed and malformed responses must remain in the run output.

## Data files

- `data/final_ground_truth_100.xlsx`: current OPP-115 annotation source; `data/ground_truth.csv` is its evaluation-ready conversion, including OPP-115 practice categories and annotator disagreement counts.
- `data/ground_truth_audit.md`: label coverage and interpretation limits.
- `data/statements.csv`: inference-only file containing only `statement_id` and `statement`.
- `prompts/harm_detection_v1.txt`: canonical prompt.
- `config/taxonomy.json`: shared harm definitions.
- `schemas/prediction.schema.json`: required output schema.

The current dataset was converted from the teammate annotation workbook. Do not replace it with a personal subset or modify labels manually.

## Security rules

- Never commit `.env` or API keys.
- Never send `ground_truth.csv` to a provider.
- Never create provider-specific prompt variants.
- Never overwrite an existing prediction run.
- Share only artifacts approved by the research team.

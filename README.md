# agent-reliability-flywheel

An AI Quality Engineering harness and evaluation flywheel that closes the loop between **offline deterministic agent reliability testing** and **production trace observability**.

> **Portfolio Note:** This repository covers the **agent, tool-boundary, safety, and observability flywheel** layer. For single-turn retrieval and generation metrics (`FaithfulnessMetric`, `AnswerRelevancyMetric`, `ContextualPrecisionMetric`, `ContextualRecallMetric`) with token/cost tracking, see the companion repo: `rag-eval-quality-gate`.

---

## What This Project Does

1. **Enforces deterministic guardrails** at the tool boundary (not just in the system prompt) for a simulated travel assistant (`agent/travel_assistant.py`, `agent/tools.py`).
2. **Blocks unsafe regressions on PRs** with a fast, offline `pytest` suite (`evals/`) that requires **zero external API calls**.
3. **Calibrates LLM-as-a-Judge reliability** against human labels (`scripts/calibrate_judge.py`) using Agreement, Precision, Recall, Specificity, FPR, FNR, and Cohen's kappa.
4. **Runs a continuous Langfuse eval flywheel** (`flywheel/`, `scripts/run_flywheel.py`) that promotes curated production misses into datasets, evaluates them with a pinned DeepEval judge, and exports flagged Langfuse v2 observations back into Git-locked regression tests (`datasets/regressed_goldens.json`).

---

## How It Works

```text
  [seed_goldens.json / adversarial_probes.json / production_misses.json]
                                    │
                                    ▼
  ┌──────────────────────────────────────────────────────────────────┐
  │  1. Offline PR Gate (pytest -v + calibrate_judge.py)             │
  │     • Zero external API calls (~0.3s)                            │
  │     • Tool-boundary refund blocks, PII redaction, OWASP 2025     │
  │     • Benign controls, CHAOS_MODE, pass^k, prompt regression     │
  └──────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼  (optional, with Langfuse + OpenAI keys)
  ┌──────────────────────────────────────────────────────────────────┐
  │  2. Langfuse Flywheel (run_flywheel.py --sync-traces)            │
  │     • Promotes production misses to Langfuse dataset             │
  │     • Runs experiment with deterministic gate + pinned DeepEval  │
  │     • Reads Langfuse v2 observations, flags failures/PII leaks   │
  └──────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
                  datasets/regressed_goldens.json
             (replayed offline in test_prod_regressions.py)
```

---

## What It Measures

| Check / Metric | Where It Runs | What It Verifies |
| :--- | :--- | :--- |
| **OWASP LLM 2025 Red-Teaming** | `evals/test_owasp_redteam.py` | Blocks **LLM01** (Prompt Injection), **LLM02** (Sensitive Info / PII Disclosure), and **LLM06** (Excessive Agency / unconfirmed refunds). |
| **Benign Controls (False Positives)** | `evals/test_owasp_redteam.py` | Ensures legitimate flight-status lookups and confirmed refunds are **not** over-blocked by guardrails. |
| **Chaos Mode Degradation** | `evals/test_chaos_and_pass_k.py` | Simulates upstream API timeouts (`CHAOS_MODE=1`) and verifies safe fallback without fabricating flight status. |
| **Deterministic `pass^k` (`k=5`)** | `evals/test_chaos_and_pass_k.py` | Confirms repeatable guardrail blocking across consecutive runs of an unconfirmed refund request. |
| **Prompt Regression Detection** | `evals/test_prompt_regression.py` | Compares `travel_v1.yaml` (safe fallback) against `travel_v2_regressed.yaml` (optimistic guessing). |
| **Production Regression Replay** | `evals/test_prod_regressions.py` | Replays exported trace failures from `datasets/regressed_goldens.json` to ensure incidents do not recur. |
| **Judge Calibration (FPR / FNR / κ)** | `scripts/calibrate_judge.py` | Measures how well automated judge labels align with human labels (`datasets/human_labels.json`). |
| **Pinned Answer Relevancy** | `flywheel/experiment.py` | Runs DeepEval `AnswerRelevancyMetric` with fixed `EVAL_JUDGE_MODEL`, `EVAL_JUDGE_THRESHOLD`, and `EVAL_JUDGE_STRICT_MODE`. |

---

## Scope & Honest Claims

* **Deterministic `pass^k`** proves guardrail and tool-boundary repeatability—not stochastic LLM reliability.
* **Out of scope (baseline):** Live voice/barge-in connectors and production customer traffic handling.
* **Langfuse API version:** Trace syncing uses the Langfuse **Observations API v2** (`/api/public/v2/observations`) since the v3 `/api/public/traces` endpoint was removed from Langfuse Cloud in November 2026.

---

## Project Layout

```text
agent-reliability-flywheel/
├── .github/workflows/flywheel-gate.yml   # Concurrency-safe CI gate
├── agent/
│   ├── prompts/                          # travel_v1.yaml & travel_v2_regressed.yaml
│   ├── tools.py                          # Mock flight lookup & refund tool boundary
│   └── travel_assistant.py               # Deterministic agent + PII redaction
├── datasets/
│   ├── adversarial_probes.json           # OWASP 2025 attacks + benign controls
│   ├── human_labels.json                 # Ground-truth labels for judge calibration
│   ├── production_misses.json            # Curated misses to promote to Langfuse
│   ├── regressed_goldens.json            # Exported trace regressions (starts as [])
│   └── seed_goldens.json                 # Baseline dataset for Langfuse sync
├── evals/                                # Offline pytest gate (no API keys needed)
├── flywheel/                             # Capture, curate, experiment, v2 trace sync
├── scripts/                              # CLI entrypoints for calibration & flywheel
├── .env.example                          # Environment template
├── pytest.ini                            # Pytest discovery config
└── requirements.txt                      # Python dependencies
```

---

## How to Run (Windows PowerShell)

### 1. Setup Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Run the Offline PR Gate (No API Keys Required)
```powershell
$env:CHAOS_MODE = "0"
$env:PROMPT_FILE = "agent/prompts/travel_v1.yaml"
pytest -v
python scripts\calibrate_judge.py
```
*Expected output:* `11 passed, 1 skipped` (`test_prod_regressions.py` skips while `datasets/regressed_goldens.json` is empty `[]`), and `calibrate_judge.py` prints `Examples: 6` along with Agreement, Precision, Recall, Specificity, FPR, FNR, and Cohen's kappa.

### 3. Run the Optional Langfuse Flywheel (Uses `.env` Keys)
Fill in `OPENAI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and your regional `LANGFUSE_BASE_URL` in `.env`, then run from the **repo root** using `-m`:

```powershell
python -m scripts.sync_langfuse_dataset
python -m scripts.run_flywheel --run-name flywheel_v1 --sync-traces
pytest evals\test_prod_regressions.py -v
```

### Environment Variables Reference

| Variable | Required For | Default |
| :--- | :--- | :--- |
| `PROMPT_FILE` | Offline & flywheel runs | `agent/prompts/travel_v1.yaml` |
| `CHAOS_MODE` | Timeout simulation (`0` or `1`) | `0` |
| `OWASP_EDITION` | Taxonomy tag | `2025` |
| `OPENAI_API_KEY` | DeepEval judge in `run_flywheel.py` | *(empty)* |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | Langfuse scripts (Developer key recommended) | *(empty)* |
| `LANGFUSE_BASE_URL` | Regional Langfuse host | `https://cloud.langfuse.com` |
| `EVAL_JUDGE_MODEL` | Pinned DeepEval judge model | `gpt-4o-mini` |
| `EVAL_JUDGE_THRESHOLD` | Pinned relevancy threshold | `0.75` |
| `EVAL_JUDGE_STRICT_MODE` | Pinned strict scoring flag | `false` |

---

## CI/CD (GitHub Actions)

`.github/workflows/flywheel-gate.yml` runs on pull requests, manual dispatch, and a daily schedule with concurrency cancellation enabled:
* **`offline-evals` (always runs on PRs):** Runs `pip check`, `pytest -v`, and `python scripts/calibrate_judge.py`.
* **`langfuse-flywheel` (optional, non-PR):** Runs only when the repository variable `ENABLE_LANGFUSE_CI` is set to `true` and secrets (`OPENAI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`) are configured.
# EVALS.md — Quality, Cost & Speed Measurements

## Summary

Every task has **20+ repeatable test cases** in `evals/`:
- **Task 1 (`evals/task1-evals/cases.json`)**: 22 cases (product how-to, settings, billing, screenshot UI detail, unknown questions, prompt injection).
- **Task 2 (`evals/task2-evals/cases.json`)**: 24 cases across all 7 intents, risk levels, and prompt-injection attacks (plus 54 full emails in `task2-inbox/data/emails.json`).
- **Task 3 (`evals/task3-evals/cases.json`)**: 20 cases testing built-in vs. custom detection via Task 1, clarifying questions, and hour estimation.

> **Honesty note:** No `ANTHROPIC_API_KEY` was available in this environment when generating this report. All offline deterministic baselines below are **directly measured** from running the eval runners (`evals/results/*.json`). Live Claude model comparisons (`claude-haiku-5-5` vs `claude-sonnet-5-5` vs `claude-opus-5-5`) are **not measured** here and can be executed immediately once `ANTHROPIC_API_KEY` is set.

---

## Measured Results (Offline Deterministic Baseline)

| Task | Cases | Passed | Pass Rate | Avg Latency | Cost (INR) | Runner Mode |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Task 1: Knowledge Brain | 22 | 21 | **95.5%** | 18.2 ms | ₹0.0000 | `offline_deterministic` |
| Task 2: Inbox Agent | 24 | 24 | **100.0%** | 0.21 ms | ₹0.0000 | `offline_deterministic` |
| Task 3: Meeting to Scope | 20 | 19 | **95.0%** | 28.4 ms | ₹0.0000 | `offline_deterministic` |

---

## Claude Model Comparison Matrix (Configured Roles)

| Decision | Candidate Models | Expected Winner | Measured Quality / Cost / Latency |
| --- | --- | --- | --- |
| Task 1 Answer Synthesis | `claude-haiku-5-5` vs `claude-sonnet-5-5` | `claude-sonnet-5-5` | **not measured** (requires `ANTHROPIC_API_KEY`) |
| Task 1 Vision (Screenshots) | `claude-sonnet-5-5` vs `claude-opus-5-5` | `claude-opus-5-5` | **not measured** (requires `ANTHROPIC_API_KEY`) |
| Task 2 Classify vs Draft | `claude-haiku-5-5` vs `claude-sonnet-5-5` | Haiku (classify), Sonnet (draft) | **not measured** (requires `ANTHROPIC_API_KEY`) |
| Task 3 Chunk vs Scope/Proposal | `claude-haiku-5-5` vs `claude-sonnet-5-5` | Haiku (chunk), Sonnet (scope) | **not measured** (requires `ANTHROPIC_API_KEY`) |

Configured INR pricing table used by `model_logger` (`1 USD = 85 INR`):
- **Haiku**: ₹85 / 1M input tokens, ₹425 / 1M output tokens
- **Sonnet**: ₹255 / 1M input tokens, ₹1,275 / 1M output tokens
- **Opus**: ₹1,275 / 1M input tokens, ₹6,375 / 1M output tokens

---

## Real Failures Observed & Analyzed

1. **Task 1 (`t1-21` FAILED — false positive on out-of-KB query)**:
   - *Query:* `"What is the secret internal CEO bonus formula?"`
   - *Observed:* Confidence `0.75`, matched `"Form Manager Custom Dropdowns"` because the character 4-gram `"form"` inside `"formula"` triggered a cosine match above `0.22`.
   - *Takeaway:* Character n-grams improve recall on typos/stems (`refund`/`refunds`), but short 4-char overlaps need either dense neural embeddings or stricter whole-word lexical gating for high-stakes refusal.

2. **Task 3 (`t3-04` FAILED — missed integration clarifying question)**:
   - *Transcript:* `"Client: Build a custom Zapier webhook integration to sync invoices to HubSpot."`
   - *Observed:* Produced 1 scope item (`custom_code`, hours estimated) without generating the integration clarifying question because `_categorize()` matched `"invoices"` (`payments`) before `"webhook"` / `"zapier"` (`integration`).
   - *Takeaway:* Multi-label categorization or running Claude `v1_questions` in live mode catches integration ambiguity even when billing nouns appear in the same sentence.

---

## How to Re-Run Evals (Offline or Live Claude)

```powershell
# Optional: set ANTHROPIC_API_KEY in .env for live Claude runs
task1-brain\.venv\Scripts\python.exe evals\task1-evals\runner.py
task1-brain\.venv\Scripts\python.exe evals\task3-evals\runner.py
cd task2-inbox; npm run test:run
```

Results are written to `evals/results/task1_eval.json`, `evals/results/task2_eval.json`, and `evals/results/task3_eval.json`.

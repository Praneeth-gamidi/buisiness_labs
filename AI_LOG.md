# AI_LOG.md

## 5 Most Useful Prompts Used

1. **Repo Audit & Gap Map**
   > "Inspect every directory in `task1-brain`, `task2-inbox`, `task3-scope`, and `evals/`. List what is actually implemented, which files are 0-byte stubs, and which bugs break tests or cross-task contracts."
   *Why useful:* Immediately exposed that Task 2/3 were empty stubs and Task 1 had critical bugs (`anthropic.messages.create` called on module instead of client, `ConfidenceScorer` returning `< 0.5` on every RRF result).

2. **Cross-Task HTTP Boundary & OpenAPI Alignment**
   > "Implement Task 2's `BrainApiClient` with Zod validation and exponential backoff retries calling Task 1's `/api/search` and `/api/answer` endpoints, plus Task 3's `Task1CapabilityCheckerAgent` to prefer built-in settings over custom code."
   *Why useful:* Enforced strict HTTP separation across Python and TypeScript without duplicating logic.

3. **Earned Auto-Send & Safety Guardrails**
   > "Define strict TypeScript rules for the 20 consecutive unmodified sends threshold, normalized similarity >= 0.98, permanent exclusion of refunds/complaints/prompt injections, and automatic revocation on quality drop."
   *Why useful:* Turned an open-ended product rule into testable, auditable state transitions.

4. **Eval Harness & Failure Analysis**
   > "Build 20+ test cases per task in `evals/`, run them, save JSON outputs, and inspect every failure instead of relaxing assertions."
   *Why useful:* Surfaced real failure modes (`t1-21` character 4-gram false positive on `"formula"` vs `"Form Manager"`, and `t3-04` single-category ordering bug).

5. **Dual-Runtime DB Portability (Postgres + Local SQLite)**
   > "Keep `docker-compose.yml` + `pgvector` working for Postgres while supporting zero-config local SQLite so all tests and services run with one command on Windows."
   *Why useful:* Enabled full local testing and one-command startup (`run.ps1`) without Docker installed.

---

## One Time We Rejected the AI / Existing Skeleton Design & Why

- **Rejected design:** In the original `task1-brain` skeleton, `VectorSearch.get_embedding()` hashed the entire string with a single SHA-256 integer (`int(hashlib.sha256(text).hexdigest(), 16)`) and `RankFusion` returned raw RRF scores (`~0.032`) directly into `ConfidenceScorer`, which required `>= 0.50` to pass.
- **Why rejected:** Because two semantically identical strings with one word changed had completely uncorrelated SHA-256 hashes, and `0.032 + 0.20 = 0.23 < 0.50` guaranteed `is_confident()` returned `False` 100% of the time—making the chatbot permanently refuse every valid question.
- **What we replaced it with:** Deterministic 256-dim feature-hashed n-gram embeddings (`vector.py`), normalized RRF scoring (`rank_fusion.py`), and evidence-weighted confidence scoring (`confidence.py`).

---

## Honest Disclosures

- **Transcripts:** `task3-scope/data/transcripts/` contains 3 realistic simulated client meeting transcripts (including a follow-up scope-change meeting) so the pipeline and diffing work end-to-end out of the box; live recorded friend role-plays can be pasted into `/ui` anytime.
- **API Keys & Commits:** `ANTHROPIC_API_KEY` was not set in this environment, so live Claude eval comparisons are marked `not measured` in `EVALS.md`. Git was not yet initialized in the workspace folder.

# AI Tech Consultant — Capstone Project

One reusable system that learns a software product from its public help center, drafts and improves customer email replies, and turns client meeting transcripts into scoped proposals.

## Project Structure

- `task1-brain/` — **Python (FastAPI + Streamlit + MCP)**: Polite sitemap crawler, Claude Vision image descriptions, incremental daily sync, hybrid search (vector + full-text), grounded chatbot with citations, and expert feedback queue.
- `task2-inbox/` — **TypeScript (Next.js + Zod + Vitest)**: Customer email triage, prompt-injection guard, HTTP client to Task 1 Brain, draft generator in tenant voice, edit-driven lesson learning with undo, and the 20-send earned auto-send rule.
- `task3-scope/` — **Python (FastAPI)**: 5-agent scoping team (chunker, clarifying questioner, Task 1 product checker, scope writer, estimator/proposal generator), follow-up meeting scope diffing, and human approval gate.
- `config/` — Tenant-specific settings (`tenant.yaml`) and model routing (`models.yaml`).
- `evals/` — 20+ test cases and automated eval runners per task.

## Quick Start (One Command)

1. Copy `.env.example` to `.env` and add `ANTHROPIC_API_KEY` **or** `GROQ_API_KEY` (if neither is set, all services run in offline deterministic mode).
2. Run locally on Windows without Docker:
   ```powershell
   .\run.ps1
   ```
   Or with Python:
   ```bash
   python run.py
   ```
   Or with Docker + Postgres/pgvector:
   ```bash
   docker compose up --build
   ```

## Service URLs

- **Task 1 Brain API & Docs:** `http://localhost:8001/docs`
- **Task 1 Chat & Expert Queue UI:** `http://localhost:8501`
- **Task 2 Inbox Agent UI:** `http://localhost:3000`
- **Task 3 Scope & Proposal UI:** `http://localhost:8002/ui`

## Running Tests & Evals

```powershell
# Task 1 tests
cd task1-brain; .\.venv\Scripts\python.exe -m pytest tests/ -v

# Task 2 typecheck + tests + 24-case eval
cd task2-inbox; npm run typecheck; npm run test:run

# Task 3 tests
cd task3-scope; ..\task1-brain\.venv\Scripts\python.exe -m pytest tests/ -v

# Task 1 & Task 3 eval runners
task1-brain\.venv\Scripts\python.exe evals\task1-evals\runner.py
task1-brain\.venv\Scripts\python.exe evals\task3-evals\runner.py
```

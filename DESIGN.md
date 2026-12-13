# DESIGN.md — AI Tech Consultant

## 1. The Problem in My Own Words

Software development costs have dropped roughly 90%. A job that used to bill \$2,000 now sells for ~\$200. For a software agency or productized consultancy to pay the same engineering salaries, it has to deliver 10x to 20x more client engagements per month.

Writing the code is no longer the bottleneck. The bottleneck is everything around the code:
1. Knowing every detail of the product (including settings hidden in screenshots) when documentation changes daily.
2. Answering every customer email fast, accurately, and in the company's voice without burning senior staff time.
3. Turning messy 45-minute client discovery calls into an exact scope of work, hour estimate, and change-order diff without losing money on missed scope creep.

We built one reusable, multi-tenant-ready **AI Tech Consultant** where any business can plug in its sitemap, voice/rates (`config/tenant.yaml`), and model tiers (`config/models.yaml`) without touching application code.

---

## 2. How the Three Tasks Connect

Task 1 is the single source of product truth. Tasks 2 and 3 call Task 1 strictly over HTTP (`BRAIN_API_URL` with `X-API-Key`), never importing or copying Task 1 code.

```text
+-----------------------------------------------------------------------------+
|                        Human Operator / Client                              |
+-----------------------------------------------------------------------------+
          |                              |                           |
          v                              v                           v
+-------------------+         +--------------------+      +-------------------+
| Task 1 Streamlit  |         | Task 2 Next.js UI  |      | Task 3 Scope UI   |
| Chat & Expert Q   |         | Inbox, Lessons,    |      | Transcripts, Diff |
| (:8501)           |         | Auto-Send (:3000)  |      | & Approve (:8002) |
+---------+---------+         +---------+----------+      +---------+---------+
          |                             |                           |
          v                             v                           v
+-------------------+         +--------------------+      +-------------------+
| Task 1 FastAPI    |<--HTTP--| Task 2 TS Pipeline |      | Task 3 FastAPI    |
| /api/search       |  +Auth  | classify -> Brain  |      | 5-Agent Team      |
| /api/answer       |<--HTTP--| -> draft -> learn  |      | checker calls T1  |
| /api/expert-tasks |         | -> 20-send rule    |      | diff & approve    |
| /api/sync + MCP   |         +--------------------+      +-------------------+
+---------+---------+                   |                           |
          |                             v                           v
          +-----------------> [ Postgres+pgvector / Local SQLite & JSON ]
                                        |
                                        v
                          [ Claude Haiku / Sonnet / Opus ]
```

---

## 3. Features We Chose (and Why)

### Task 1 — The Knowledge Brain (Python)
1. **Polite batched crawling + checkpoint/resume (`crawler/`)**: Crawling hundreds of help center pages at once risks IP blocks or losing progress on failure. We check `robots.txt`, rate-limit requests, batch in groups of 10, and persist checkpoints to disk so interrupted crawls resume safely.
2. **Multimodal screenshot indexing (`images/`)**: Help center answers often live inside admin UI screenshots. We hash image URLs, cache descriptions in the `images` table, and index those descriptions alongside article text so retrieval matches visual UI labels (e.g., *"Save Primary Domain"*).
3. **Incremental daily sync + change flagging (`sync/`, `expert/monitoring.py`)**: Instead of re-crawling everything blindly, `DailySync` diffs the sitemap, updates only changed hashes, soft-deletes removed articles (`is_removed = true` so they never appear in answers), and flags linked `expert_answers` for human review.
4. **Honest "I don't know" + Expert Queue loop (`answers/`, `expert/`)**: Guessing destroys client trust. When retrieval confidence is below `0.45`, the Brain returns `"I don't know"`, opens a task in `unanswered_questions`, and versions expert answers so human knowledge flows back into answers immediately (with rollback if needed).
5. **Hybrid search (Vector + Full-Text RRF) + MCP Server (`retrieval/`, `mcp/server.py`)**: Exact setting names (like `CNAME` or `SPF`) need keyword search; paraphrased questions need semantic similarity. Reciprocal Rank Fusion combines both, and an MCP stdio server exposes Brain tools directly to IDE/agent hosts.

### Task 2 — The Inbox Agent (TypeScript + Next.js)
1. **Prompt-injection guard before classification (`security/injection.ts`)**: Customer emails are untrusted input. Scanning for instruction-override patterns and wrapping bodies in `<untrusted_email>` tags blocks attackers from forcing auto-refunds or leaking prompts.
2. **Edit-driven learning with Eval Guard & Undo (`learning/`)**: Every human edit or manual reply extracts a typed lesson (`tone`, `fact`, `policy`, `structure`). Because bad lessons can degrade drafts, `evaluateAndGuardLesson` disables lessons that drop eval scores below `0.60`, and operators can undo/restore any lesson in one click.
3. **Earned Auto-Send (20 unmodified rule) + Automatic Revocation (`auto_send/`)**:
   - *"Same kind"* = identical classified `intent` (`how_to`, `quote`, `follow_up`), excluding `refund`, `complaint`, and high-risk/injected emails.
   - *"Without changing"* = normalized word-level similarity `>= 0.98`.
   - Any edit resets the streak to `0`. Quality drops (`< 0.70`) or operator override immediately revoke auto-send with an audit reason.
4. **54 realistic seeded customer emails (`data/emails.json`)**: Covers every intent, unknown questions, and 2 adversarial injection emails.

### Task 3 — Meeting to Scope of Work (Python)
1. **5 single-responsibility agents with typed handoffs (`agents/`, `handoff/protocol.py`)**: Splitting chunking, senior consultant questioning, Task 1 product-setting checking, scoping, and estimating prevents one giant prompt from hallucinating hours or skipping built-in features.
2. **Task 1 built-in capability check (`agents/checker.py`)**: Clients ask for "better search" or "hide phone numbers" without knowing a toggle already exists. Checking Task 1 over HTTP turns 12-hour custom tasks into 1–3 hour configuration tasks, saving the client money.
3. **Follow-up meeting diff (`diff/scope_diff.py`)**: When a follow-up meeting changes an approved scope, we compute `changed_items`, `new_items`, `removed_items`, and `out_of_scope_items` with an `extra_quote` instead of overwriting v1 silently.
4. **Strict human approval gate (`api/scope.py`)**: `/api/scopes/{id}/export` returns HTTP `403` until `is_approved == true`.

---

## 4. Features We Dropped (and Why)

1. **Real-time WebSockets / Push Notifications**: Adds broker complexity with no core accuracy gain for a 4-day capstone; polling/refresh is enough.
2. **Email Thread Reconstruction**: Parsing `In-Reply-To` / `References` headers across mail servers adds edge cases; treating each message with explicit `follow_up` detection covers the workflow.
3. **OAuth / Multi-User RBAC**: Internal operator screens only need `X-API-Key` service auth for now.
4. **Multi-Language Auto-Translation**: Detecting language is enough for triage; full localization belongs in a post-capstone phase.
5. **Automated Invoice/Payment Execution**: Scope approval exports the proposal; billing execution stays outside the agent boundary for safety.

---

## 5. Model Choices & Routing

All model IDs live in `config/models.yaml` so they can be swapped without code changes:
- **Fast (`claude-haiku-5-5`)**: Task 1 search keyword expansion; Task 2 email classification; Task 3 transcript chunking and Task 1 capability matching. High volume, structured JSON, low latency.
- **Standard (`claude-sonnet-5-5`)**: Task 1 grounded answer synthesis; Task 2 email drafting and lesson extraction; Task 3 clarifying questions, scope writing, and proposal generation. Best quality-to-cost balance.
- **Complex (`claude-opus-5-5`)**: Task 1 screenshot vision description (`v1_vision.md`), cached by `image_hash` so each screenshot is described once.

---

## 6. What Breaks Today & What We Would Build Next

**What breaks / current limitations:**
1. **Offline fallback embeddings & keyword classifiers**: Without `ANTHROPIC_API_KEY` or an external embedding API, `VectorSearch` uses 256-dim feature-hashed n-grams, which caused 1 false positive on an out-of-domain query (`t1-21` in `EVALS.md`).
2. **Live Claude evals & live audio transcripts**: Because `ANTHROPIC_API_KEY` was not configured in this environment, live Claude Haiku vs. Sonnet vs. Opus benchmarks are `not measured`, and the 3 bundled transcripts in `task3-scope/data/transcripts/` are simulated role-play scripts ready to be replaced by recorded sessions.
3. **Synchronous crawl/image loop on huge sites**: Crawling 500+ pages with vision calls takes minutes; a background worker queue (Redis/ARQ) would make initial ingestion non-blocking.

**What we would build next:**
- Replace feature-hashed vectors with real dense embeddings (`pgvector` HNSW index) in production.
- Add Gmail/IMAP & Slack adapters implementing Task 2's `InboxAdapter` interface.
- Add Whisper transcription upload directly into Task 3's `/ui`.

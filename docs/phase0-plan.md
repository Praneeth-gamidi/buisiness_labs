# Phase 0: Plan and Skeleton

## Proposed Repo Layout

```
Buisiness_Labs/
├── .github/
│   ├── copilot-instructions.md
│   └── workflows/
│       └── ci.yml
├── docker-compose.yml
├── docker/
│   ├── postgres/
│   │   └── init.sql
│   └── nginx/
│       └── nginx.conf
├── task1-brain/
│   ├── prompts/
│   │   ├── v1_search.md
│   │   ├── v1_answer.md
│   │   ├── v1_vision.md
│   │   └── v1_extraction.md
│   ├── src/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app
│   │   ├── config.py            # Config loading (tenant, models)
│   │   ├── models.py            # Pydantic models
│   │   ├── crawler/
│   │   │   ├── __init__.py
│   │   │   ├── sitemap.py        # Sitemap parser
│   │   │   ├── page_fetcher.py   # Page fetcher with rate limiting
│   │   │   └── checkpoint.py    # Crawl state persistence
│   │   ├── images/
│   │   │   ├── __init__.py
│   │   │   ├── descriptor.py     # Claude vision image description
│   │   │   └── cache.py          # Image hash caching
│   │   ├── sync/
│   │   │   ├── __init__.py
│   │   │   ├── daily_sync.py     # Detect add/update/remove
│   │   │   └── content_hash.py   # Content hash computation
│   │   ├── retrieval/
│   │   │   ├── __init__.py
│   │   │   ├── vector.py         # Vector search
│   │   │   ├── fulltext.py       # Postgres full-text
│   │   │   └── rank_fusion.py    # Hybrid ranking
│   │   ├── answers/
│   │   │   ├── __init__.py
│   │   │   ├── generator.py      # Answer generation with citations
│   │   │   └── confidence.py     # Evidence confidence scoring
│   │   ├── expert/
│   │   │   ├── __init__.py
│   │   │   ├── queue.py          # Unanswered question -> task
│   │   │   ├── answer.py         # Expert answer versioning
│   │   │   └── monitoring.py     # Flag when related article changes
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── search.py         # /search endpoint
│   │   │   ├── answer.py         # /answer endpoint
│   │   │   ├── feedback.py       # /feedback endpoint
│   │   │   ├── expert_tasks.py   # /expert-tasks endpoint
│   │   │   └── auth.py           # API key auth
│   │   ├── mcp/
│   │   │   ├── __init__.py
│   │   │   └── server.py         # MCP server
│   │   ├── screens/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py           # Streamlit chat screen
│   │   │   └── expert_queue.py   # Streamlit expert queue
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── connection.py     # Postgres connection
│   │   │   └── schema.py         # SQLAlchemy models
│   │   └── model_logging/
│   │       └── model_logger.py   # Model call logging (tokens, cost, latency)
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_crawler.py
│   │   ├── test_sync.py
│   │   ├── test_retrieval.py
│   │   ├── test_api.py
│   │   └── test_evals.py
│   ├── pyproject.toml
│   ├── uv.lock
│   └── Dockerfile
├── task2-inbox/
│   ├── prompts/
│   │   ├── v1_classify.md
│   │   ├── v1_draft.md
│   │   └── v1_extract_lesson.md
│   ├── src/
│   │   ├── __init__.ts
│   │   ├── config.ts            # Config loading
│   │   ├── types.ts             # Shared types
│   │   ├── adapter/
│   │   │   ├── index.ts         # Inbox adapter interface
│   │   │   └── local.ts         # Local seeded implementation
│   │   ├── pipeline/
│   │   │   ├── index.ts
│   │   │   ├── classify.ts      # Intent, risk, urgency
│   │   │   ├── brain_client.ts  # Generated from Task 1 OpenAPI
│   │   │   ├── draft.ts         # Draft in tenant voice
│   │   │   └── queue.ts         # Review queue
│   │   ├── learning/
│   │   │   ├── index.ts
│   │   │   ├── extract.ts       # Extract lessons from edits
│   │   │   ├── apply.ts         # Apply lessons with eval guard
│   │   │   └── undo.ts          # Undo capability
│   │   ├── auto_send/
│   │   │   ├── index.ts
│   │   │   ├── grant.ts         # Grant auto-send rule
│   │   │   └── revoke.ts        # Revoke conditions
│   │   ├── security/
│   │   │   ├── index.ts
│   │   │   └── injection.ts     # Prompt injection detection
│   │   ├── screen/
│   │   │   ├── index.tsx
│   │   │   └── inbox.tsx        # Next.js screen
│   │   └── model_logging/
│   │       └── model_logger.ts  # Model call logging
│   ├── tests/
│   │   ├── setup.ts
│   │   ├── test_classify.test.ts
│   │   ├── test_pipeline.test.ts
│   │   ├── test_learning.test.ts
│   │   ├── test_auto_send.test.ts
│   │   └── test_evals.test.ts
│   ├── openapi/
│   │   └── brain-client.ts      # Generated from Task 1
│   ├── package.json
│   ├── tsconfig.json
│   ├── vitest.config.ts
│   └── Dockerfile
├── task3-scope/
│   ├── prompts/
│   │   ├── v1_chunk.md
│   │   ├── v1_questions.md
│   │   ├── v1_check_task1.md
│   │   ├── v1_scope.md
│   │   └── v1_proposal.md
│   ├── src/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app
│   │   ├── config.py
│   │   ├── models.py
│   │   ├── agents/
│   │   │   ├── __init__.py
│   │   │   ├── base.py          # Base agent class
│   │   │   ├── chunker.py       # Transcript chunking
│   │   │   ├── questioner.py    # Clarifying questions
│   │   │   ├── checker.py       # Check against Task 1
│   │   │   ├── scoper.py        # Scope of work generation
│   │   │   └── estimator.py     # Hour ranges and pricing
│   │   ├── handoff/
│   │   │   ├── __init__.py
│   │   │   └── protocol.py      # Typed handoff between agents
│   │   ├── diff/
│   │   │   ├── __init__.py
│   │   │   └── scope_diff.py    # Follow-up meeting diff
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── scope.py         # Scope API endpoints
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── connection.py
│   │   │   └── schema.py
│   │   └── model_logging/
│   │       └── model_logger.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_agents.test.py
│   │   ├── test_diff.test.py
│   │   └── test_evals.test.py
│   ├── pyproject.toml
│   ├── uv.lock
│   └── Dockerfile
├── evals/
│   ├── task1-evals/
│   │   ├── cases.json
│   │   └── runner.py
│   ├── task2-evals/
│   │   ├── cases.json
│   │   └── runner.ts
│   ├── task3-evals/
│   │   ├── cases.json
│   │   └── runner.py
│   └── common/
│       ├── models.py
│       └── runner.py
├── docs/
│   ├── notes.md
│   ├── DESIGN.md
│   ├── EVALS.md
│   ├── README.md
│   └── AI_LOG.md
└── config/
    ├── tenant.yaml              # Business-specific config
    └── models.yaml               # Model IDs
```

## Data Model

### Shared (Postgres)

```sql
-- Articles (Task 1)
CREATE TABLE articles (
    id SERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    category TEXT,
    folder TEXT,
    lastmod TIMESTAMP WITH TIME ZONE,
    crawled_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    is_removed BOOLEAN DEFAULT FALSE,
    embedding vector(1536),
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || content)) STORED
);

-- Images (Task 1)
CREATE TABLE images (
    id SERIAL PRIMARY KEY,
    article_id INTEGER REFERENCES articles(id),
    image_url TEXT NOT NULL,
    image_hash TEXT NOT NULL,
    position INTEGER,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    UNIQUE(article_id, image_hash)
);

-- Expert Answers (Task 1)
CREATE TABLE expert_answers (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    version INTEGER NOT NULL,
    article_id INTEGER REFERENCES articles(id), -- NULL if no related article
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    is_current BOOLEAN DEFAULT TRUE,
    flag_change BOOLEAN DEFAULT FALSE -- Flag if related article changed
);

-- Unanswered Questions (Task 1)
CREATE TABLE unanswered_questions (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    resolved BOOLEAN DEFAULT FALSE
);

-- Model Call Logs (All tasks)
CREATE TABLE model_calls (
    id SERIAL PRIMARY KEY,
    task TEXT NOT NULL, -- 'brain', 'inbox', 'scope'
    model_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cost_inr NUMERIC(10,2),
    latency_ms INTEGER,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- Feedback (Task 1)
CREATE TABLE feedback (
    id SERIAL PRIMARY KEY,
    answer_id INTEGER, -- Can be article-based or expert answer
    rating INTEGER CHECK (rating >= 1 AND rating <= 5),
    comment TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- Inbox Items (Task 2)
CREATE TABLE inbox_items (
    id SERIAL PRIMARY KEY,
    external_id TEXT UNIQUE,
    from_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    intent TEXT NOT NULL,
    risk_level TEXT NOT NULL,
    urgency TEXT NOT NULL,
    draft_response TEXT,
    citations JSONB,
    status TEXT NOT NULL, -- 'pending', 'reviewed', 'sent', 'skipped'
    auto_send BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- Lessons (Task 2)
CREATE TABLE lessons (
    id SERIAL PRIMARY KEY,
    lesson_type TEXT NOT NULL, -- 'tone', 'fact', 'policy', 'structure'
    content TEXT NOT NULL,
    source_inbox_id INTEGER REFERENCES inbox_items(id),
    is_active BOOLEAN DEFAULT TRUE,
    eval_score NUMERIC(3,2), -- NULL if not measured
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- Auto Send Rules (Task 2)
CREATE TABLE auto_send_rules (
    id SERIAL PRIMARY KEY,
    intent TEXT NOT NULL,
    consecutive_sends INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    revoked_reason TEXT
);

-- Scopes (Task 3)
CREATE TABLE scopes (
    id SERIAL PRIMARY KEY,
    meeting_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    transcript TEXT NOT NULL,
    scope_items JSONB NOT NULL,
    assumptions JSONB NOT NULL,
    total_hours_low INTEGER NOT NULL,
    total_hours_high INTEGER NOT NULL,
    total_price_low NUMERIC(10,2) NOT NULL,
    total_price_high NUMERIC(10,2) NOT NULL,
    is_approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

-- Scope Diffs (Task 3)
CREATE TABLE scope_diffs (
    id SERIAL PRIMARY KEY,
    previous_scope_id INTEGER REFERENCES scopes(id),
    current_scope_id INTEGER REFERENCES scopes(id),
    changed_items JSONB,
    new_items JSONB,
    removed_items JSONB,
    out_of_scope_items JSONB,
    extra_quote NUMERIC(10,2)
);
```

## Task 1 API Contract (OpenAPI)

```yaml
openapi: 3.0.0
info:
  title: Brain API
  version: 1.0.0
servers:
  - url: http://localhost:8001

security:
  - ApiKeyAuth: []

components:
  securitySchemes:
    ApiKeyAuth:
      type: apiKey
      in: header
      name: X-API-Key

  schemas:
    SearchRequest:
      type: object
      required:
        - query
      properties:
        query:
          type: string
        top_k:
          type: integer
          default: 5
        filters:
          type: object
          properties:
            category:
              type: string

    SearchResult:
      type: object
      properties:
        url:
          type: string
        title:
          type: string
        snippet:
          type: string
        score:
          type: number

    AnswerRequest:
      type: object
      required:
        - question
      properties:
        question:
          type: string
        conversation_history:
          type: array
          items:
            type: object
            properties:
              role:
                type: string
              content:
                type: string

    AnswerResponse:
      type: object
      required:
        - answer
        - citations
        - confidence
      properties:
        answer:
          type: string
        citations:
          type: array
          items:
            type: object
            properties:
              url:
                type: string
              title:
                type: string
              relevance:
                type: number
        confidence:
          type: number
          minimum: 0
          maximum: 1
        is_from_expert:
          type: boolean
          default: false

    FeedbackRequest:
      type: object
      required:
        - answer_id
        - rating
      properties:
        answer_id:
          type: string
        rating:
          type: integer
          minimum: 1
          maximum: 5
        comment:
          type: string

    ExpertTask:
      type: object
      properties:
        id:
          type: string
        question:
          type: string
        created_at:
          type: string
          format: date-time
        resolved:
          type: boolean

    ExpertAnswerRequest:
      type: object
      required:
        - task_id
        - answer
      properties:
        task_id:
          type: string
        answer:
          type: string
        article_id:
          type: string

    ErrorResponse:
      type: object
      properties:
        error:
          type: string
        detail:
          type: string

paths:
  /health:
    get:
      summary: Health check
      security: []
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string

  /search:
    post:
      summary: Search knowledge base
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/SearchRequest'
      responses:
        '200':
          description: Search results
          content:
            application/json:
              schema:
                type: object
                properties:
                  results:
                    type: array
                    items:
                      $ref: '#/components/schemas/SearchResult'
        '400':
          description: Bad request
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorResponse'

  /answer:
    post:
      summary: Get answer to question
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/AnswerRequest'
      responses:
        '200':
          description: Answer with citations
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AnswerResponse'
        '400':
          description: Bad request
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorResponse'

  /feedback:
    post:
      summary: Submit feedback on answer
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/FeedbackRequest'
      responses:
        '200':
          description: Feedback recorded
          content:
            application/json:
              schema:
                type: object
                properties:
                  message:
                    type: string

  /expert-tasks:
    get:
      summary: List expert tasks
      parameters:
        - name: resolved
          in: query
          schema:
            type: boolean
      responses:
        '200':
          description: List of tasks
          content:
            application/json:
              schema:
                type: object
                properties:
                  tasks:
                    type: array
                    items:
                      $ref: '#/components/schemas/ExpertTask'

    post:
      summary: Submit expert answer
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ExpertAnswerRequest'
      responses:
        '200':
          description: Answer recorded
          content:
            application/json:
              schema:
                type: object
                properties:
                  message:
                    type: string
```

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              Customer / Expert                                │
└─────────────────────────────────────────────────────────────────────────────┘
                                          │
                    ┌─────────────────────┼─────────────────────┐
                    │                     │                     │
                    ▼                     ▼                     ▼
┌───────────────────────────┐  ┌───────────────────────────┐  ┌───────────────────────────┐
│   Streamlit Screen (T1)   │  │   Next.js Screen (T2)     │  │   FastAPI API (T3)        │
│   - Chat                  │  │   - Inbox Review          │  │   - Scope Management      │
│   - Expert Queue          │  │   - Edit/Send             │  │   - Export (with approval)│
└─────────────┬─────────────┘  └─────────────┬─────────────┘  └─────────────┬─────────────┘
              │                              │                              │
              │ HTTP                         │ HTTP                         │ HTTP
              ▼                              ▼                              ▼
┌───────────────────────────┐  ┌───────────────────────────┐  ┌───────────────────────────┐
│     FastAPI (Task 1)      │  │     Next.js API (Task 2)   │  │     FastAPI (Task 3)      │
│     - /search             │  │     - /classify           │  │     - /process-meeting    │
│     - /answer             │  │     - /draft              │  │     - /get-scope          │
│     - /feedback           │  │     - /send               │  │     - /diff              │
│     - /expert-tasks       │  │     - /lesson             │  │     - /approve            │
│     - MCP Server          │  │     - /auto-send          │  │                           │
└─────────────┬─────────────┘  └─────────────┬─────────────┘  └─────────────┬─────────────┘
              │                              │                              │
              │                              │ HTTP (Brain Client)         │
              │                              ▼                              │
              │                 ┌───────────────────────────┐             │
              │                 │                          │             │
              └─────────────────┼──────────────────────────┼─────────────┘
                                ▼                          ▼
                    ┌───────────────────────────────────────────────────┐
                    │              Postgres + pgvector                   │
                    │  - articles, images, expert_answers, model_calls   │
                    │  - inbox_items, lessons, auto_send_rules          │
                    │  - scopes, scope_diffs                             │
                    └───────────────────────────────────────────────────┘
                                │
                                ▼
                    ┌───────────────────────────┐
                    │      Claude API            │
                    │  - Haiku, Sonnet, Opus    │
                    └───────────────────────────┘
```

## Task Connection Flow

1. **Task 2 → Task 1**: When drafting an email response, Task 2 calls Task 1's `/answer` endpoint to get relevant knowledge. Task 2 also calls `/search` for classification context.

2. **Task 3 → Task 1**: When scoping a meeting, Task 3 calls Task 1's `/search` endpoint to check if requests exist in the knowledge base.

3. **Task 2 → Task 1 (Expert Queue)**: When a fact correction is extracted from an edited email, Task 2 sends it to Task 1's `/expert-tasks` endpoint.

4. **All Tasks → Postgres**: All tasks share the same Postgres database but work in separate table namespaces (prefixes or schemas).

## Unmentioned Client Needs (Real Clients Would Pay For)

1. **Multi-tenant support**: The ability to serve multiple businesses from a single deployment, with isolated data and tenant-specific configurations. Currently, we have a single tenant config.

2. **Analytics dashboard**: A dashboard showing response times, auto-send rates, common questions, expert queue backlog, and scope conversion metrics. Business owners want visibility into ROI.

3. **Scheduling integration**: The inbox agent should detect appointment requests and integrate with calendars (Google Calendar, Calendly) to book meetings automatically.

4. **Export to CRM**: When a prospect is identified in the inbox, push the conversation and lead info to a CRM (HubSpot, Salesforce).

5. **Proposal templates**: For Task 3, the ability to save proposal templates and reuse them for similar scoping sessions, with variable substitution.

6. **Voice/chat support**: The knowledge brain should also support voice queries and live chat widgets on the customer's website.

7. **SLA monitoring**: Track response times against SLAs and alert when deadlines are approaching or missed.

8. **Knowledge graph**: Beyond vector search, build a knowledge graph to capture relationships between concepts (e.g., "setting X is related to feature Y").

9. **A/B testing for prompts**: The ability to A/B test different prompt versions and automatically deploy the winner based on metrics.

10. **Invoice generation**: After a scope is approved, automatically generate an invoice from the proposal.

## Features to Drop (with Reasons)

1. **Real-time notifications**: No push notifications or webhooks for new expert tasks or inbox items. Reason: Adds complexity (WebSocket infrastructure, queuing) without core value. Polling is sufficient for a 4-day capstone.

2. **Multi-language support**: No translation or non-English handling beyond detection. Reason: The spec already mentions detecting non-English emails but handling them requires translation APIs and culturally-aware prompt engineering, which is out of scope.

3. **Image search in answers**: While we describe images, we don't search by image content or include images in answers. Reason: Vision search is complex and the use case (help center text answers) doesn't strongly justify it.

4. **Conversation memory across sessions**: No persistent conversation history for users. Reason: The chat is primarily for experts to teach the system, not for end-users with persistent identities. Session-based is sufficient.

5. **Rate limiting per API key**: No per-key rate limiting. Reason: Internal system, no public API exposure. Basic auth is enough.

6. **Audit log for data changes**: No detailed audit trail of who changed what. Reason: Overkill for a capstone. The model_calls table provides sufficient logging.

7. **Caching of model responses**: No Redis or in-memory cache for repeated queries. Reason: Simple implementation, low traffic expected. Can add later if needed.

8. **Backup/restore functionality**: No automated backup management. Reason: Managed Postgres handles backups. For local dev, docker volumes persist data.

9. **OAuth integration**: No OAuth for authentication (Google, Microsoft). Reason: Overkill. API key auth is sufficient for internal use.

10. **Email thread handling**: No email thread reconstruction (grouping related emails). Reason: Adds significant complexity (headers, references). Treating each email independently is acceptable for the capstone scope.

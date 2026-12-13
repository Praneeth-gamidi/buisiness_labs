-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Articles (Task 1)
CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    category TEXT,
    folder TEXT,
    lastmod TIMESTAMP WITH TIME ZONE,
    crawled_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    is_removed BOOLEAN DEFAULT FALSE,
    embedding vector(1536),
    embedding_json TEXT,
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || content)) STORED
);

CREATE INDEX IF NOT EXISTS idx_articles_embedding ON articles USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_articles_tsv ON articles USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_articles_content_hash ON articles (content_hash);
CREATE INDEX IF NOT EXISTS idx_articles_url ON articles (url);

-- Images (Task 1)
CREATE TABLE IF NOT EXISTS images (
    id SERIAL PRIMARY KEY,
    article_id INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    image_url TEXT NOT NULL,
    image_hash TEXT NOT NULL,
    position INTEGER,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(article_id, image_hash)
);

CREATE INDEX IF NOT EXISTS idx_images_article_id ON images (article_id);
CREATE INDEX IF NOT EXISTS idx_images_hash ON images (image_hash);

-- Expert Answers (Task 1)
CREATE TABLE IF NOT EXISTS expert_answers (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    version INTEGER NOT NULL,
    article_id INTEGER REFERENCES articles(id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    is_current BOOLEAN DEFAULT TRUE,
    flag_change BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_expert_answers_question ON expert_answers USING GIN (to_tsvector('english', question));
CREATE INDEX IF NOT EXISTS idx_expert_answers_current ON expert_answers (is_current) WHERE is_current = TRUE;

-- Unanswered Questions (Task 1)
CREATE TABLE IF NOT EXISTS unanswered_questions (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    resolved BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_unanswered_resolved ON unanswered_questions (resolved) WHERE resolved = FALSE;

-- Model Call Logs (All tasks)
CREATE TABLE IF NOT EXISTS model_calls (
    id SERIAL PRIMARY KEY,
    task TEXT NOT NULL,
    model_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cost_inr NUMERIC(10,2),
    latency_ms INTEGER,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_model_calls_task ON model_calls (task);
CREATE INDEX IF NOT EXISTS idx_model_calls_created_at ON model_calls (created_at);

-- Feedback (Task 1)
CREATE TABLE IF NOT EXISTS feedback (
    id SERIAL PRIMARY KEY,
    answer_id INTEGER,
    rating INTEGER CHECK (rating >= 1 AND rating <= 5),
    comment TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_feedback_answer_id ON feedback (answer_id);

-- Inbox Items (Task 2)
CREATE TABLE IF NOT EXISTS inbox_items (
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
    status TEXT NOT NULL,
    auto_send BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_inbox_status ON inbox_items (status);
CREATE INDEX IF NOT EXISTS idx_inbox_intent ON inbox_items (intent);
CREATE INDEX IF NOT EXISTS idx_inbox_created_at ON inbox_items (created_at);

-- Lessons (Task 2)
CREATE TABLE IF NOT EXISTS lessons (
    id SERIAL PRIMARY KEY,
    lesson_type TEXT NOT NULL,
    content TEXT NOT NULL,
    source_inbox_id INTEGER REFERENCES inbox_items(id),
    is_active BOOLEAN DEFAULT TRUE,
    eval_score NUMERIC(3,2),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lessons_active ON lessons (is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_lessons_type ON lessons (lesson_type);

-- Auto Send Rules (Task 2)
CREATE TABLE IF NOT EXISTS auto_send_rules (
    id SERIAL PRIMARY KEY,
    intent TEXT NOT NULL,
    consecutive_sends INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    revoked_reason TEXT
);

CREATE INDEX IF NOT EXISTS idx_auto_send_intent ON auto_send_rules (intent) WHERE is_active = TRUE;

-- Scopes (Task 3)
CREATE TABLE IF NOT EXISTS scopes (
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
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scopes_meeting_id ON scopes (meeting_id);
CREATE INDEX IF NOT EXISTS idx_scopes_approved ON scopes (is_approved) WHERE is_approved = FALSE;

-- Scope Diffs (Task 3)
CREATE TABLE IF NOT EXISTS scope_diffs (
    id SERIAL PRIMARY KEY,
    previous_scope_id INTEGER REFERENCES scopes(id),
    current_scope_id INTEGER REFERENCES scopes(id),
    changed_items JSONB,
    new_items JSONB,
    removed_items JSONB,
    out_of_scope_items JSONB,
    extra_quote NUMERIC(10,2)
);

CREATE INDEX IF NOT EXISTS idx_scope_diffs_current ON scope_diffs (current_scope_id);

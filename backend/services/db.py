import asyncpg

from config import settings

_pool: asyncpg.Pool | None = None

_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_email TEXT NOT NULL,
    name TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#2563eb',
    context_prompt TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS project_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversations (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_email  TEXT NOT NULL,
    title       TEXT NOT NULL DEFAULT 'Nieuw gesprek',
    project_id  UUID REFERENCES projects(id) ON DELETE SET NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'image')),
    content         TEXT NOT NULL,
    model           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS usage_logs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_email    TEXT NOT NULL,
    model         TEXT NOT NULL,
    input_tokens  INT NOT NULL DEFAULT 0,
    output_tokens INT NOT NULL DEFAULT 0,
    cost_usd      NUMERIC(10,6) NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS gpts (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    creator_email        TEXT NOT NULL,
    name                 TEXT NOT NULL,
    description          TEXT,
    instructions         TEXT NOT NULL,
    model                TEXT NOT NULL DEFAULT 'gpt-4o',
    color                TEXT NOT NULL DEFAULT '#2563eb',
    is_shared            BOOLEAN NOT NULL DEFAULT true,
    is_agent             BOOLEAN NOT NULL DEFAULT false,
    report_placeholders  JSONB NOT NULL DEFAULT '[]',
    report_template      TEXT,
    report_template_name TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE gpts ADD COLUMN IF NOT EXISTS report_placeholders  JSONB NOT NULL DEFAULT '[]';
ALTER TABLE gpts ADD COLUMN IF NOT EXISTS report_template      TEXT;
ALTER TABLE gpts ADD COLUMN IF NOT EXISTS report_template_name TEXT;
ALTER TABLE gpts ADD COLUMN IF NOT EXISTS is_agent             BOOLEAN NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS user_profiles (
    user_email    TEXT PRIMARY KEY,
    display_name  TEXT,
    field_of_work TEXT,
    hobbies       TEXT,
    preferences   TEXT,
    writing_style TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS message_feedback (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id      UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    user_email      TEXT NOT NULL,
    rating          SMALLINT NOT NULL CHECK (rating IN (1, -1)),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(message_id, user_email)
);

CREATE INDEX IF NOT EXISTS idx_feedback_message ON message_feedback(message_id);

CREATE TABLE IF NOT EXISTS user_roles (
    user_email  TEXT PRIMARY KEY,
    role        TEXT NOT NULL DEFAULT 'gebruiker'
                    CHECK (role IN ('gebruiker', 'management', 'admin')),
    assigned_by TEXT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_gpts_creator ON gpts(creator_email);
CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_email, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_user_project ON conversations(user_email, project_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_project_files_project ON project_files(project_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_usage_user_time ON usage_logs(user_email, created_at DESC);

CREATE TABLE IF NOT EXISTS workflows (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    creator_email TEXT NOT NULL,
    name          TEXT NOT NULL,
    description   TEXT,
    color         TEXT NOT NULL DEFAULT '#2563eb',
    is_shared     BOOLEAN NOT NULL DEFAULT true,
    inputs        JSONB NOT NULL DEFAULT '[]',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_workflows_creator ON workflows(creator_email);

CREATE TABLE IF NOT EXISTS workflow_steps (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id    UUID NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
    position       INT NOT NULL,
    name           TEXT NOT NULL DEFAULT '',
    system_prompt  TEXT NOT NULL DEFAULT '',
    tools          JSONB NOT NULL DEFAULT '[]',
    context_files  JSONB NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_workflow_steps_wf ON workflow_steps(workflow_id, position);
"""


async def init_pool() -> None:
    global _pool
    _pool = await asyncpg.create_pool(
        settings.database_url,
        min_size=1,
        max_size=10,
        command_timeout=10,
        timeout=5,
    )
    async with _pool.acquire() as conn:
        await conn.execute(_SCHEMA)


async def close_pool() -> None:
    if _pool:
        await _pool.close()


def get_pool() -> asyncpg.Pool:
    assert _pool is not None, "Database pool not initialised"
    return _pool

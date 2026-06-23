import asyncpg

from config import settings

_pool: asyncpg.Pool | None = None

_SCHEMA = """
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS tenants (
    id         TEXT PRIMARY KEY,
    name       TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO tenants (id, name)
VALUES ('default', 'Default tenant')
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id TEXT NOT NULL DEFAULT 'default',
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
    tenant_id   TEXT NOT NULL DEFAULT 'default',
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
    tenant_id     TEXT NOT NULL DEFAULT 'default',
    user_email    TEXT NOT NULL,
    model         TEXT NOT NULL,
    input_tokens  INT NOT NULL DEFAULT 0,
    output_tokens INT NOT NULL DEFAULT 0,
    cost_usd      NUMERIC(10,6) NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS gpts (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id            TEXT NOT NULL DEFAULT 'default',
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
    tenant_id     TEXT NOT NULL DEFAULT 'default',
    user_email    TEXT NOT NULL,
    display_name  TEXT,
    field_of_work TEXT,
    hobbies       TEXT,
    preferences   TEXT,
    writing_style TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, user_email)
);

CREATE TABLE IF NOT EXISTS message_feedback (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       TEXT NOT NULL DEFAULT 'default',
    message_id      UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    user_email      TEXT NOT NULL,
    rating          SMALLINT NOT NULL CHECK (rating IN (1, -1)),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(message_id, user_email)
);

CREATE TABLE IF NOT EXISTS user_roles (
    tenant_id   TEXT NOT NULL DEFAULT 'default',
    user_email  TEXT NOT NULL,
    role        TEXT NOT NULL DEFAULT 'gebruiker'
                    CHECK (role IN ('gebruiker', 'management', 'admin')),
    assigned_by TEXT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, user_email)
);

ALTER TABLE projects ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE usage_logs ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE gpts ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE message_feedback ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE user_roles ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';

ALTER TABLE user_profiles DROP CONSTRAINT IF EXISTS user_profiles_pkey;
ALTER TABLE user_profiles ADD CONSTRAINT user_profiles_pkey PRIMARY KEY (tenant_id, user_email);
ALTER TABLE user_roles DROP CONSTRAINT IF EXISTS user_roles_pkey;
ALTER TABLE user_roles ADD CONSTRAINT user_roles_pkey PRIMARY KEY (tenant_id, user_email);

CREATE INDEX IF NOT EXISTS idx_feedback_message ON message_feedback(message_id);

CREATE TABLE IF NOT EXISTS app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_projects_tenant_user ON projects(tenant_id, user_email, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_gpts_creator ON gpts(creator_email);
CREATE INDEX IF NOT EXISTS idx_gpts_tenant_creator ON gpts(tenant_id, creator_email);
CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_email, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_tenant_user ON conversations(tenant_id, user_email, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_user_project ON conversations(user_email, project_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_tenant_user_project ON conversations(tenant_id, user_email, project_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_project_files_project ON project_files(project_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_usage_user_time ON usage_logs(user_email, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_usage_tenant_user_time ON usage_logs(tenant_id, user_email, created_at DESC);

CREATE TABLE IF NOT EXISTS workflows (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id     TEXT NOT NULL DEFAULT 'default',
    creator_email TEXT NOT NULL,
    name          TEXT NOT NULL,
    description   TEXT,
    color         TEXT NOT NULL DEFAULT '#2563eb',
    is_shared     BOOLEAN NOT NULL DEFAULT true,
    inputs        JSONB NOT NULL DEFAULT '[]',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE workflows ADD COLUMN IF NOT EXISTS tenant_id TEXT NOT NULL DEFAULT 'default';
CREATE INDEX IF NOT EXISTS idx_workflows_creator ON workflows(creator_email);
CREATE INDEX IF NOT EXISTS idx_workflows_tenant_creator ON workflows(tenant_id, creator_email);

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

_TENANT_SCOPED_TABLES = (
    "projects",
    "conversations",
    "usage_logs",
    "gpts",
    "user_profiles",
    "message_feedback",
    "user_roles",
    "workflows",
)


def _normalize_tenant_id(value: str | None) -> str:
    tenant_id = (value or "default").strip().lower()
    return tenant_id or "default"


def _configured_default_tenant_id() -> str:
    return _normalize_tenant_id(settings.default_tenant_id or settings.azure_tenant_id)


async def _bootstrap_default_tenant(conn: asyncpg.Connection) -> None:
    tenant_id = _configured_default_tenant_id()
    await conn.execute(
        """
        INSERT INTO tenants (id, name)
        VALUES ($1, $2)
        ON CONFLICT (id) DO UPDATE
            SET name = COALESCE(EXCLUDED.name, tenants.name)
        """,
        tenant_id,
        tenant_id,
    )
    if tenant_id == "default":
        return
    for table in _TENANT_SCOPED_TABLES:
        await conn.execute(
            f"UPDATE {table} SET tenant_id=$1 WHERE tenant_id='default'",
            tenant_id,
        )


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
        await _bootstrap_default_tenant(conn)


async def close_pool() -> None:
    if _pool:
        await _pool.close()


def get_pool() -> asyncpg.Pool:
    assert _pool is not None, "Database pool not initialised"
    return _pool

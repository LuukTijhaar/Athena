# Athena AI Platform

Athena is a multi-tenant AI platform for organization-scoped chat, projects, custom GPTs, workflows, document attachments, web research, image generation, and a sandboxed Python code runner.

## Architecture

- `backend/`: FastAPI API, auth, tenant-aware data access, chat orchestration, admin APIs.
- `frontend/`: Next.js interface for conversations, projects, GPTs, workflows, profile, usage, and admin.
- `code-runner/`: isolated FastAPI service for executing Python snippets and returning generated files.
- `docker-compose.yml`: local PostgreSQL and code-runner services.

Athena does not include Weaviate, RAG, or a central knowledgebase. Knowledgebase and consensus-style retrieval should live in a separate system and be integrated deliberately if needed.

## Tenancy

Tenant isolation is based on `User.tenant_id`. Azure AD tokens use the `tid` claim. Local/default deployments can use `DEFAULT_TENANT_ID`.

Tenant-scoped data:

- projects and project files through project ownership
- conversations and messages
- usage logs
- GPTs and workflows, where `is_shared=true` means shared within the tenant
- user profiles and roles
- message feedback

Bootstrap admins are configured with `BOOTSTRAP_ADMIN_EMAILS`, a comma-separated list of email addresses.

## Local Development

Backend:

```powershell
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Infrastructure:

```powershell
docker compose up -d postgres code-runner
```

Copy `.env.example` to `.env` and fill in Azure, LLM provider, Tavily, and database values.

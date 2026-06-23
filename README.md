# Athena

Athena is a multi-tenant AI assistant platform for organization-scoped chat, projects, custom GPTs, workflows, document attachments, web research, image generation, and sandboxed Python execution.

This fork removes the legacy customer-specific branding and the Weaviate/RAG knowledgebase layer. Retrieval and consensus workflows are expected to live in a separate system.

## Quick Start

```powershell
docker compose up -d postgres code-runner

cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

cd ..\frontend
npm install
npm run dev
```

Configure `.env` from `.env.example`.

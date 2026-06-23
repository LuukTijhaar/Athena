# bind AI Platform

Centrale AI omgeving voor bind (mens, omgeving, ingenieurs). Een interne chat interface waarmee 25 collega's toegang hebben tot meerdere LLMs, gekoppeld aan de bind kennisbank via OneDrive/SharePoint.

## Stack

- **Frontend**: Next.js 15 (TypeScript, App Router)
- **Backend**: FastAPI (Python 3.12)
- **LLM routing**: LiteLLM (Claude, GPT, Gemini)
- **Vector DB**: Weaviate Cloud (`https://te9ehej...c0.eu-central-1.aws.weaviate.cloud`)
- **Auth**: Microsoft MSAL / Azure AD SSO — token validatie via Graph API `/v1.0/me`
- **Database**: PostgreSQL via Docker (`postgres:postgres@localhost:5432/aibind`)
- **Data**: Microsoft Graph API (OneDrive, SharePoint, Teams)

## Project structure

```
/frontend        # Next.js app (poort 2026)
  /src/components
    ChatWindow.tsx          # hoofd state container
    ConversationSidebar.tsx # tabs: Gesprekken / GPTs
    MessageList.tsx         # markdown rendering + reply
    MessageInput.tsx        # input + bijlage + reply preview
    MarkdownContent.tsx     # react-markdown + syntax highlighting
    ProjectPanel.tsx        # contextprompt + projectbestanden
    GptFormModal.tsx        # GPT aanmaken / bewerken
    DocumentUpload.tsx      # kennisbank upload
    UsageModal.tsx          # tokenverbruik per model
  /src/lib/api.ts           # alle API calls
  /src/types/chat.ts        # TypeScript types
/backend         # FastAPI app (poort 8000)
  /routers
    chat.py           # POST /chat — context injectie + LiteLLM
    conversations.py  # CRUD /conversations
    documents.py      # /documents (upload, extract, search, ingest)
    gpts.py           # CRUD /gpts
    image.py          # POST /image (gpt-image-1)
    projects.py       # CRUD /projects + /projects/{id}/files
    usage.py          # GET /usage/me
  /services
    db.py      # asyncpg pool + schema
    llm.py     # LiteLLM wrapper
    rag.py     # Weaviate zoeken
    graph.py   # Microsoft Graph API
  /models
    chat.py    # ChatRequest, ChatResponse, Message
    user.py    # User
```

## Opstarten (lokaal)

### Vereisten
- Python venv staat in `C:\venvs\aibind\`
- Node.js geïnstalleerd
- Docker draait met PostgreSQL container (`postgres-db`)
- `.env` staat in de projectroot met alle keys

### Backend
```cmd
cd backend
C:\venvs\aibind\Scripts\uvicorn main:app --reload --port 8000
```

### Frontend
```cmd
cd frontend
npm run dev
```
Frontend draait op **http://localhost:2026**
Backend draait op **http://localhost:8000**

### Packages installeren (eerste keer of na wijziging)
```cmd
# Backend
C:\venvs\aibind\Scripts\pip install -r backend\requirements.txt

# Frontend
cd frontend && npm install
```

### Database starten
```cmd
docker start postgres-db
```
Schema wordt automatisch aangemaakt bij backend-startup via `services/db.py`.

### Tests & Lint
```cmd
# Backend
C:\venvs\aibind\Scripts\pytest backend
C:\venvs\aibind\Scripts\ruff check backend

# Frontend
cd frontend && npm test
cd frontend && npm run lint
```

## Bekende problemen

### MSAL "Token acquisition in iframe failed due to timeout"
**Opgelost** — `frontend/src/lib/msal.ts` gebruikt nu `localStorage` (was `sessionStorage`) met
`storeAuthStateInCookie: true`. De `getToken` helper in `ChatWindow.tsx` valt bij een silent-auth
fout automatisch terug op `acquireTokenPopup`.

Als het toch optreedt (bijv. na een lange sessie): doe een **hard refresh (Ctrl+Shift+R)** — er
verschijnt dan een kort loginpopup waarna alles verder werkt.

### LiteLLM Bedrock/SageMaker warnings bij opstarten
`No module named 'botocore'` — deze warnings zijn onschadelijk, AWS wordt niet gebruikt.

## Code conventions

- Python: type hints overal, Pydantic voor alle request/response modellen
- TypeScript: strict mode, named exports, geen `any`
- Async/await voor alle LLM en Graph API calls
- Geen hardcoded API keys — altijd via environment variables
- LiteLLM voor alle LLM calls, nooit direct provider SDK aanroepen
- Elke LLM call logt `user_id`, `model`, `input_tokens`, `output_tokens`, `cost_usd` in `usage_logs`

## Datamodel (PostgreSQL)

```sql
projects        (id, user_email, name, color, context_prompt)
project_files   (id, project_id, filename, content)
conversations   (id, user_email, title, project_id)
messages        (id, conversation_id, role, content, model)
gpts            (id, creator_email, name, description, instructions, model, color, is_shared)
usage_logs      (id, user_email, model, input_tokens, output_tokens, cost_usd)
```

## Key patterns

**LLM call via LiteLLM:**
```python
from litellm import acompletion

response = await acompletion(
    model="claude-sonnet-4-6",
    messages=messages,
    metadata={"user_id": user.email}
)
```

**Auth — frontend MSAL (`frontend/src/lib/msal.ts`):**
```ts
// cache: localStorage (niet sessionStorage) + cookie fallback
cacheLocation: "localStorage",
storeAuthStateInCookie: true,

// getToken in ChatWindow: silent → popup fallback
try { result = await instance.acquireTokenSilent(...) }
catch { result = await instance.acquireTokenPopup(...) }
```

**Auth — backend token validatie via Graph API (geen JWKS):**
```python
async with httpx.AsyncClient() as client:
    resp = await client.get("https://graph.microsoft.com/v1.0/me",
        headers={"Authorization": f"Bearer {token}"})
if resp.status_code != 200:
    raise HTTPException(401)
```

**RAG queries:**
Gebruik `services/rag.py` — niet rechtstreeks Weaviate aanspreken vanuit routers.

**Project context injectie in chat:**
Volgorde in `routers/chat.py`: GPT instructies → project context → RAG chunks → tekstbijlage → beeldbijlage → LiteLLM call.

## Do not

- Nooit `console.log` of `print()` in productie code — gebruik de logger
- Nooit een model hardcoden in een router — modelnaam komt altijd van de request of config
- Nooit Weaviate direct aanspreken buiten `services/rag.py`
- Geen synchrone functies voor I/O operaties
- Nooit de Microsoft token zelf valideren met JWKS — altijd via Graph API `/v1.0/me`

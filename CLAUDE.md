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
    ConversationSidebar.tsx # tabs: Gesprekken / GPTs / Workflows
    MessageList.tsx         # markdown rendering + reply + feedback
    MessageInput.tsx        # input + bijlage + reply preview
    MarkdownContent.tsx     # react-markdown + syntax highlighting
    ProjectPanel.tsx        # contextprompt + projectbestanden
    GptFormModal.tsx        # GPT aanmaken / bewerken
    WorkflowFormModal.tsx   # workflow aanmaken / bewerken (multi-step)
    WorkflowInputModal.tsx  # run-dialoog met inputvelden
    AdminModal.tsx          # beheer: gebruik, feedback, rollen, instellingen
    OnboardingChat.tsx      # intake-flow nieuwe gebruikers
    DocumentUpload.tsx      # kennisbank upload
    UsageModal.tsx          # tokenverbruik per model
  /src/lib/api.ts           # alle API calls
  /src/types/chat.ts        # TypeScript types
/backend         # FastAPI app (poort 8000)
  /routers
    chat.py           # POST /chat + /chat/stream — context injectie + LiteLLM
    conversations.py  # CRUD /conversations + feedback + auto-titel
    documents.py      # /documents (upload, extract, search, ingest)
    gpts.py           # CRUD /gpts
    workflows.py      # CRUD /workflows + POST /workflows/{id}/run (SSE)
    image.py          # POST /image (gpt-image-1)
    projects.py       # CRUD /projects + /projects/{id}/files
    admin.py          # GET/PATCH /admin — gebruik, feedback, rollen, instellingen
    profile.py        # GET/PATCH /profile/me
    usage.py          # GET /usage/me
  /services
    db.py             # asyncpg pool + schema
    llm.py            # LiteLLM wrapper
    rag.py            # Weaviate zoeken (intern — via domains/knowledge)
    graph.py          # Microsoft Graph API (intern — via domains/knowledge)
    search.py         # Tavily web/deep search (intern — via domains/web_research)
    app_settings.py   # key/value instellingen uit DB
    profiles.py       # gebruikersprofiel helpers
    code_runner.py    # code interpreter sandbox
    /domains          # MCP-ready domeinservices (zie sectie hieronder)
      base.py         # DomainService protocol + DomainResult dataclass
      knowledge.py    # interne kennisbank, OneDrive, SharePoint, Teams
      web_research.py # Tavily, Consensus, externe web/news research
      government_data.py  # overheids-API's: BAG, CBS, Kadaster, RDW, etc.
      business_systems.py # Simplicate, CRM, projecten, uren, offertes
      domain_tools.py     # PV*SOL, solar calculators, specialistische tools
  /models
    chat.py    # ChatRequest, ChatResponse, Message
    user.py    # User
    documents.py  # DocumentChunk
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

## Optimalisatieplan

Dit plan komt uit een code-review van de huidige staat van de app. Pak de stappen bij voorkeur in deze volgorde op: eerst kapotte routes en dubbele logica, daarna performance en onderhoudbaarheid.

### 1. Fix projectbestand-upload ✓
Opgelost — `backend/routers/projects.py` roept `_extract_text(raw, name)` correct aan.

### 2. Maak een gedeelde chat context-builder
- `backend/routers/chat.py` heeft al `_build_messages` voor `POST /chat`, maar `POST /chat/stream` bouwt dezelfde context grotendeels opnieuw op.
- Doel: een enkele pipeline voor GPT instructies, projectcontext, web/deep search, RAG, tekstbijlagen en beeldbijlagen.
- Verwachte aanpak:
  - Extract een service/helper, bijvoorbeeld `prepare_chat_context(...)`.
  - Laat streaming optioneel status-events ontvangen via een callback of async generator.
  - Verifieer dat `/chat` en `/chat/stream` dezelfde contextvolgorde gebruiken.

### 3. Verminder frontend renders tijdens streaming
- In `frontend/src/components/ChatWindow.tsx` triggert elk token een `setMessages`.
- Verwachte aanpak:
  - Buffer streaming tokens in een ref (al gedeeltelijk gedaan).
  - Flush hooguit eenmaal per animation frame.
  - Scroll alleen als de gebruiker onderaan zit of als streaming actief is.

### 4. Maak RAG I/O minder blokkerend
- `backend/services/rag.py` maakt per call een sync Weaviate client aan binnen async routes.
- Verwachte aanpak:
  - Centraliseer de client lifecycle, of voer sync Weaviate calls uit via threadpool.
  - Routers mogen `rag.py` niet meer direct aanroepen — alleen via `domains/knowledge`.

### 5. Optimaliseer gesprekken opslaan
- `backend/routers/conversations.py` heeft append-only logica maar verwijdert nog bij edits.
- Verwachte aanpak:
  - Voeg transactionele checks toe zodat een gebruiker geen gesprek van iemand anders overschrijft.

### 6. Voeg gerichte database-indexen toe
- Kansrijke extra indexen:
  - `project_files(project_id, created_at)`
  - `conversations(user_email, project_id, updated_at DESC)`

### 7. Normaliseer encoding en zichtbare tekst
- Controleer mojibake (`â€"`, `ðŸ"Š`) in bestandsinhoud en vervang naar UTF-8.

---

## Domeinarchitectuur & MCP-ready service boundaries

### Waarom domeinservices

Nieuwe integraties (overheids-API's, Simplicate, PV*SOL, enz.) mogen **niet** als losse API-calls rechtstreeks in routers of chat-handlers belanden. Elke integratie gaat in een **domeinservice** in `backend/services/domains/`. Dit zorgt dat:

1. businesslogica gescheiden blijft van LLM/tool-calling code
2. elke domeinservice later als zelfstandige **MCP-server** gepubliceerd kan worden zonder de rest van de app aan te raken
3. rechten, rate limiting, logging en caching gecentraliseerd zijn per domein

### De vijf domeinen

| Domein | Map | Huidige services | Toekomstige bronnen |
|---|---|---|---|
| `knowledge` | `domains/knowledge.py` | `rag.py`, `graph.py` | OneDrive, SharePoint, Teams, intranet |
| `web-research` | `domains/web_research.py` | `search.py` (Tavily) | Consensus, news API's, company research |
| `government-data` | `domains/government_data.py` | — | BAG, CBS, Kadaster, RDW, subsidies, data.overheid.nl |
| `business-systems` | `domains/business_systems.py` | — | Simplicate, CRM, projecten, uren, offertes, facturen |
| `domain-tools` | `domains/domain_tools.py` | — | PV*SOL, solar calculators, specialistische simulaties |

**Grensregels:**
- `knowledge` bevat **uitsluitend** interne / vertrouwde bronnen. Andere rechten, betrouwbaarheid en privacyregels dan externe web-bronnen.
- `web-research` bevat externe, publieke bronnen (Tavily, Consensus). Nooit intern materiaal.
- `government-data` is één domeinlaag/MCP-server met **losse adapters** per API-familie (BAG-adapter, CBS-adapter, etc.). Geen honderden losse servers.
- `business-systems` heeft klantdata, schrijfrechten en audit-logging nodig — blijft apart.
- `domain-tools` heeft inputvalidatie, simulaties en specialistische outputformaten — blijft apart.

### Standaard interface

Elke domeinservice implementeert het protocol uit `services/domains/base.py`:

```python
class DomainService(Protocol):
    async def search(self, query: str, **kwargs) -> list[DomainResult]: ...
    async def get(self, resource_id: str, **kwargs) -> DomainResult | None: ...
    async def execute(self, action: str, params: dict, user: User) -> dict: ...
    def list_capabilities(self) -> list[str]: ...
```

- `search()` — lees-only query, veilig voor automatische tool-calling
- `get()` — ophalen van één specifieke resource op ID
- `execute()` — muterende actie, vereist `user` context voor logging; standaard beperkt of achter human approval
- `list_capabilities()` — beschrijft beschikbare tools/acties (basis voor MCP `list_tools`)

### Toekomstige MCP-servers

Wanneer een domein rijp genoeg is voor externe blootstelling, kan de bijbehorende service direct als MCP-server gepubliceerd worden:

```
knowledge-mcp         ← services/domains/knowledge.py
web-research-mcp      ← services/domains/web_research.py
government-data-mcp   ← services/domains/government_data.py
business-systems-mcp  ← services/domains/business_systems.py
domain-tools-mcp      ← services/domains/domain_tools.py
```

De rest van de applicatie merkt niets van die transitie: routers blijven dezelfde `domains/*.py` importeren.

### Security & governance regels

- **API keys, OAuth-tokens en service accounts blijven server-side.** Nooit doorgeven aan LLM of client.
- **Read-only tools eerst.** Schrijfacties (`execute()`) pas toevoegen met expliciete permissiecheck en logging.
- **Tool-call logging**: elke aanroep vanuit LLM-context logt `user_email`, `domain`, `action`, `timestamp`, `params_summary` (geen raw credentials) en `result_status`.
- **Rate limiting en caching** per domein configureren via `app_settings`; betaalde/private API's extra bewaken.
- **Agents mogen geen raw API-clients aanroepen** buiten de domeinservices om. Routers ook niet.
- Onderscheid in code: functies die een externe API muteren krijgen een `_write` suffix of een aparte methode, zodat ze niet per ongeluk worden aangeroepen vanuit read-only context.

### Huidige mapping (bestaand → domein)

| Bestaande service | Domein | Status |
|---|---|---|
| `services/rag.py` | `knowledge` | Gewrapt in `domains/knowledge.py` |
| `services/graph.py` | `knowledge` | Gewrapt (TODO: GraphDriveAdapter) |
| `services/search.py` | `web-research` | Gewrapt in `domains/web_research.py` |
| Overheids-API's | `government-data` | TODO — adapters aanmaken |
| Simplicate | `business-systems` | TODO — adapter aanmaken |
| PV\*SOL / calculators | `domain-tools` | TODO — adapter aanmaken |

---

## Code conventions

- Python: type hints overal, Pydantic voor alle request/response modellen
- TypeScript: strict mode, named exports, geen `any`
- Async/await voor alle LLM en Graph API calls
- Geen hardcoded API keys — altijd via environment variables
- LiteLLM voor alle LLM calls, nooit direct provider SDK aanroepen
- Elke LLM call logt `user_id`, `model`, `input_tokens`, `output_tokens`, `cost_usd` in `usage_logs`
- Nieuwe externe integraties landen altijd in `backend/services/domains/` — nooit rechtstreeks in routers

## Datamodel (PostgreSQL)

```sql
projects        (id, user_email, name, color, context_prompt)
project_files   (id, project_id, filename, content)
conversations   (id, user_email, title, project_id)
messages        (id, conversation_id, role, content, model)
gpts            (id, creator_email, name, description, instructions, model, color, is_shared)
workflows       (id, creator_email, name, description, color, is_shared, inputs JSONB)
workflow_steps  (id, workflow_id, position, name, system_prompt, tools JSONB, context_files JSONB)
usage_logs      (id, user_email, model, input_tokens, output_tokens, cost_usd)
message_feedback (id, message_id, user_email, rating)
user_roles      (user_email, role)
user_profiles   (user_email, display_name, field_of_work, preferences, writing_style)
app_settings    (key, value)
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

**Domeinservice aanroepen vanuit router:**
```python
from services.domains.knowledge import KnowledgeDomain

knowledge = KnowledgeDomain()
results = await knowledge.search(query, collection="BindKennisbank")
# Gebruik results[i].content, results[i].source, results[i].confidence
```

**Nieuwe externe API integreren (checklist):**
1. Bepaal het domein (`knowledge` / `web-research` / `government-data` / `business-systems` / `domain-tools`)
2. Maak een adapter-class in `services/domains/{domein}.py`
3. Implementeer `search()`, `get()` en/of `execute()` conform het protocol in `base.py`
4. Voeg `list_capabilities()` toe (voor toekomstige MCP tool-listing)
5. Sla API keys op via environment variables en `.env`
6. Voeg rate limiting en logging toe voor betaalde API's
7. Roep de adapter aan vanuit de router of `chat.py` — niet de raw API-client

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
Via `services/domains/knowledge.py` — niet meer rechtstreeks `services/rag.py` vanuit routers.

**Project context injectie in chat:**
Volgorde in `routers/chat.py`: GPT instructies → project context → RAG chunks (via `knowledge`) → web search (via `web_research`) → tekstbijlage → beeldbijlage → LiteLLM call.

## Do not

- Nooit `console.log` of `print()` in productie code — gebruik de logger
- Nooit een model hardcoden in een router — modelnaam komt altijd van de request of `app_settings`
- Nooit Weaviate direct aanspreken buiten `services/domains/knowledge.py` of `services/rag.py`
- Nooit een externe API (Tavily, Graph, Simplicate, overheids-API's) rechtstreeks aanroepen vanuit een router — altijd via de bijbehorende domeinservice in `services/domains/`
- Geen synchrone functies voor I/O operaties
- Nooit de Microsoft token zelf valideren met JWKS — altijd via Graph API `/v1.0/me`
- Nooit nieuwe integraties als losse helper-functies in `routers/chat.py` plaatsen — dat is precies de verspreide logica die we willen voorkomen

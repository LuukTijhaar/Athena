import json
import uuid

import httpx
from config import settings
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from auth import get_current_user
from models.chat import ChatRequest, ChatResponse, Message
from models.user import User
from routers.gpts import get_gpt_data
from litellm import acompletion
from litellm.utils import completion_cost  # type: ignore[import-untyped]
from services import code_runner, llm
from services.db import get_pool
from services.domains.knowledge import KnowledgeDomain
from services.domains.web_research import WebResearchDomain
from services.profiles import build_user_profile_context

_knowledge = KnowledgeDomain()
_web_research = WebResearchDomain()

router = APIRouter(prefix="/chat", tags=["chat"])

PYTHON_TOOL = {
    "type": "function",
    "function": {
        "name": "run_python",
        "description": (
            "Voer Python code uit in een geïsoleerde sandbox. "
            "Sla gegenereerde bestanden op in de huidige map met een duidelijke bestandsnaam. "
            "Beschikbare packages: pandas, openpyxl, xlsxwriter, matplotlib, seaborn, "
            "numpy, python-docx, reportlab, fpdf2, Pillow, jinja2, scipy. "
            "Gebruik print() voor output. Geen internetverbinding beschikbaar."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code om uit te voeren"},
            },
            "required": ["code"],
        },
    },
}

KNOWLEDGE_TOOL = {
    "type": "function",
    "function": {
        "name": "search_kennisbank",
        "description": (
            "Doorzoek de interne kennisbank van bind voor documenten, projecten, "
            "rapporten en interne informatie. Gebruik dit voor bind-specifieke vragen."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "De zoekopdracht"},
            },
            "required": ["query"],
        },
    },
}

WEB_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Zoek actuele informatie op het internet. Gebruik dit voor externe, "
            "publieke informatie die niet in de interne kennisbank staat."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "De zoekopdracht"},
                "deep": {
                    "type": "boolean",
                    "description": "True voor diepgaand onderzoek met meerdere queries, False voor een snelle zoekactie",
                },
            },
            "required": ["query"],
        },
    },
}

AGENT_TOOLS = [KNOWLEDGE_TOOL, WEB_TOOL, PYTHON_TOOL]


async def _execute_agent_tool(name: str, args: dict) -> str:
    if name == "search_kennisbank":
        results = await _knowledge.search(args.get("query", ""), limit=5)
        if not results:
            return "Geen resultaten gevonden in de kennisbank."
        return "\n\n".join(f"[{r.source}]\n{r.content}" for r in results)

    if name == "web_search":
        query = args.get("query", "")
        if args.get("deep"):
            results, answer = await _web_research.deep_search(query)
        else:
            results, answer = await _web_research.web_search(query)
        parts: list[str] = []
        if answer:
            parts.append(f"Samenvatting: {answer}")
        parts.extend(
            f"[{r.get('title', '')}]({r.get('url', '')})\n{r.get('content', '')}"
            for r in results[:5]
        )
        return "\n\n".join(parts) if parts else "Geen resultaten gevonden."

    if name == "run_python":
        result = await code_runner.run_python(args.get("code", ""))
        output = result.get("stdout", "")
        if result.get("stderr"):
            output += f"\nFout:\n{result['stderr']}"
        return output or "(geen output)"

    return f"Onbekende tool: {name}"


SYSTEM_PROMPT = """Je bent de AI-assistent van bind (mens, omgeving, ingenieurs).
Je helpt medewerkers met vragen over projecten, documenten en werkzaamheden.
Antwoord altijd in het Nederlands, tenzij de gebruiker een andere taal gebruikt.
Wees bondig en to-the-point. Spreek collega's aan met 'je', 'jij' of bindiaan. Je heet bind ai.
Als je de vraag niet weet, zeg dan dat je het niet weet en geef geen antwoord.

## Verheldering bij vage verzoeken
Als een verzoek meerdere interpretaties heeft of te breed is om gericht te beantwoorden, stel dan EERST 1 tot 3 korte verhelderende vragen voordat je gaat zoeken of iets genereert. Ga pas aan de slag als de intentie duidelijk is.

## Keuze-knoppen
Als je de gebruiker een keuze wilt geven (ja/nee, of een beperkt aantal opties), gebruik dan dit formaat op een eigen regel aan het EINDE van je bericht:
[[Optie A | Optie B | Optie C]]
Gebruik dit bij verhelderende vragen of wanneer een snelle keuze het gesprek vooruit helpt. Maximaal 4 opties, elk kort (1-5 woorden). Combineer het altijd met een tekstuele vraag erboven. Voorbeelden:
- Ja/nee: [[Ja | Nee]]
- Sport: [[Voetbal | Darts | Tennis | Andere sport]]
- Formaat: [[Tabel in chat | Excel-bestand | Grafiek]]

## Webzoeken
Als een gebruiker vraagt om iets op te zoeken of actuele informatie wil en er staan GEEN webresultaten in je context, wijs hen dan op de "Web zoeken"-toggle of "Deep search"-knop in de interface.

## Code interpreter
Als de code-interpreter actief is en je een bestand moet genereren (Excel, Word, PDF, grafiek etc.), gebruik dan altijd de run_python tool. Sla bestanden op met een beschrijvende naam zodat de gebruiker ze direct kan downloaden."""


def _search_answer_rules(raw_query: str) -> str:
    return _web_research.build_data_table_instructions(raw_query)


def _latest_user_query(messages: list[Message]) -> str:
    return next((m.content for m in reversed(messages) if m.role == "user"), "")


def _insert_context(messages: list[Message], content: str) -> None:
    messages.insert(1, Message(role="system", content=content))


def _build_deep_search_context(raw_query: str, results: list[dict], tavily_answer: str | None, result_mode: bool) -> str:
    numbered = "\n\n".join(
        f"[{i + 1}] {r['title']}\nURL: {r['url']}\n{r['content']}"
        for i, r in enumerate(results[:10 if result_mode else 6])
    )
    context_parts: list[str] = []
    if tavily_answer:
        context_parts.append(f"Zoekmachine-samenvatting:\n{tavily_answer}")
    if numbered:
        context_parts.append(f"Bronnen:\n\n{numbered}")
    return (
        "Deep search is actief en heeft de volgende actuele webresultaten opgehaald. "
        "Schrijf een goed gestructureerd antwoord op basis hiervan. "
        "Verwijs naar bronnen met [1], [2] etc. "
        "Zeg NIET dat de gebruiker web search of deep search moet inschakelen - dat is al gedaan. "
        "De bronnenlijst wordt automatisch getoond - noem ze niet opnieuw aan het einde.\n\n"
        + "\n\n".join(context_parts)
        + _search_answer_rules(raw_query)
    )


def _build_web_search_context(raw_query: str, results: list[dict], tavily_answer: str | None) -> str:
    context_parts: list[str] = []
    if tavily_answer:
        context_parts.append(f"Samenvatting: {tavily_answer}")
    if results:
        context_parts.append("\n\n".join(f"[{r['title']}]({r['url']})\n{r['content']}" for r in results))
    return (
        "Web zoeken is actief en heeft de volgende actuele resultaten opgehaald. "
        "Gebruik ze als primaire bron en verwijs naar de URL's waar relevant. "
        "Zeg NIET dat de gebruiker web search moet inschakelen - dat is al gedaan. "
        "De bronnenlijst wordt automatisch getoond - noem ze niet opnieuw aan het einde.\n\n"
        + "\n\n".join(context_parts)
        + _search_answer_rules(raw_query)
    )


async def _hydrate_result_pages(results: list[dict], limit: int) -> None:
    if not results:
        return
    full_contents = await _web_research.extract_full_content([r["url"] for r in results[:limit]])
    for r in results:
        if r["url"] in full_contents:
            r["content"] = full_contents[r["url"]][:limit * 2000]


def _add_rag_context(messages: list[Message], chunks) -> None:
    if chunks:
        context = "\n\n".join(f"[{c.source}]\n{c.content}" for c in chunks)
        _insert_context(messages, f"Gebruik de onderstaande kennisbank-fragmenten als context:\n\n{context}")


def _add_attachment_context(messages: list[Message], body: ChatRequest) -> None:
    if body.attachment_text:
        _insert_context(
            messages,
            f"De gebruiker heeft het volgende document bijgevoegd ({body.attachment_name}):\n\n{body.attachment_text}",
        )


def _apply_image_attachment(litellm_messages: list, body: ChatRequest) -> None:
    if not body.attachment_image:
        return
    for i in range(len(litellm_messages) - 1, -1, -1):
        if litellm_messages[i]["role"] == "user":
            litellm_messages[i]["content"] = [
                {"type": "text", "text": litellm_messages[i]["content"]},
                {"type": "image_url", "image_url": {"url": f"data:{body.attachment_mime};base64,{body.attachment_image}"}},
            ]
            break


async def _load_project_context(project_id: str, user_email: str) -> tuple[str | None, list[str]]:
    pool = get_pool()
    pid = uuid.UUID(project_id)
    project = await pool.fetchrow(
        "SELECT context_prompt FROM projects WHERE id=$1 AND user_email=$2",
        pid, user_email,
    )
    if not project:
        return None, []
    files = await pool.fetch(
        "SELECT filename, content FROM project_files WHERE project_id=$1 ORDER BY created_at ASC",
        pid,
    )
    return project["context_prompt"], [f"[{r['filename']}]\n{r['content']}" for r in files]


async def _resolve_system_and_model(body: ChatRequest) -> tuple[str, str, bool]:
    active_model = body.model
    if body.gpt_id:
        gpt = await get_gpt_data(body.gpt_id)
        if gpt:
            system_text, active_model, is_agent = gpt
            return system_text, active_model, is_agent
    return SYSTEM_PROMPT, active_model, False


async def _build_project_context_message(project_id: str, user_email: str) -> Message | None:
    proj_prompt, proj_files = await _load_project_context(project_id, user_email)
    parts: list[str] = []
    if proj_prompt and proj_prompt.strip():
        parts.append(proj_prompt.strip())
    if proj_files:
        parts.append("Projectdocumenten:\n\n" + "\n\n---\n\n".join(proj_files))
    if not parts:
        return None
    return Message(role="system", content="\n\n".join(parts))


async def _build_messages(body: ChatRequest, user_email: str, user_name: str = "") -> tuple[list, str, list[dict]]:
    """Shared message pipeline. Returns (litellm_messages, active_model, sources)."""
    system_text, active_model, _ = await _resolve_system_and_model(body)

    messages: list = [Message(role="system", content=system_text)] + [m for m in body.messages if m.role != "image"]
    sources: list[dict] = []

    user_profile = await build_user_profile_context(user_email, user_name)
    if user_profile:
        _insert_context(messages, user_profile)

    if body.project_id:
        project_context = await _build_project_context_message(body.project_id, user_email)
        if project_context:
            messages.insert(1, project_context)

    raw_query = _latest_user_query(body.messages)

    if (body.deep_search or body.use_web_search) and _web_research.is_large_data_request(raw_query):
        messages.insert(1, Message(
            role="system",
            content=(
                "Beantwoord niet met webresultaten. Stel in plaats daarvan de volgende afbakenvraag aan de gebruiker:\n\n"
                f"{_web_research.build_large_data_scope_message(raw_query)}"
            ),
        ))

    elif body.deep_search:
        results, tavily_answer = await _web_research.deep_search(raw_query)
        if results or tavily_answer:
            sources = results
            numbered = "\n\n".join(
                f"[{i + 1}] {r['title']}\nURL: {r['url']}\n{r['content']}"
                for i, r in enumerate(results[:10])
            )
            context_parts = []
            if tavily_answer:
                context_parts.append(f"Zoekmachine-samenvatting:\n{tavily_answer}")
            if numbered:
                context_parts.append(f"Bronnen:\n\n{numbered}")
            messages.insert(1, Message(
                role="system",
                content=(
                    "Deep search is actief en heeft de volgende actuele webresultaten opgehaald. "
                    "Schrijf een goed gestructureerd antwoord op basis hiervan. "
                    "Verwijs naar bronnen met [1], [2] etc. "
                    "Zeg NIET dat de gebruiker web search of deep search moet inschakelen — dat is al gedaan. "
                    "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                    + "\n\n".join(context_parts)
                    + _search_answer_rules(raw_query)
                ),
            ))
        else:
            messages.insert(1, Message(
                role="system",
                content=(
                    "Deep search is actief maar leverde geen resultaten op. "
                    "Beantwoord op basis van je eigen kennis en geef aan dat je geen actuele bronnen hebt gevonden."
                ),
            ))

    elif body.use_web_search:
        rewritten = await _web_research.rewrite_query(raw_query)
        results, tavily_answer = await _web_research.web_search(rewritten)
        if results and _web_research.is_result_query(raw_query):
            await _hydrate_result_pages(results, 4)
        if results or tavily_answer:
            sources = results
            context_parts = []
            if tavily_answer:
                context_parts.append(f"Samenvatting: {tavily_answer}")
            context_parts.append("\n\n".join(f"[{r['title']}]({r['url']})\n{r['content']}" for r in results))
            messages.insert(1, Message(
                role="system",
                content=(
                    "Web zoeken is actief en heeft de volgende actuele resultaten opgehaald. "
                    "Gebruik ze als primaire bron en verwijs naar de URL's waar relevant. "
                    "Zeg NIET dat de gebruiker web search moet inschakelen — dat is al gedaan. "
                    "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                    + "\n\n".join(context_parts)
                    + _search_answer_rules(raw_query)
                ),
            ))
        else:
            messages.insert(1, Message(
                role="system",
                content=(
                    "Web zoeken is actief maar leverde geen resultaten op. "
                    "Beantwoord op basis van je eigen kennis."
                ),
            ))

    if body.use_rag:
        chunks = await _knowledge.search(raw_query, collection=body.rag_collection)
        _add_rag_context(messages, chunks)

    _add_attachment_context(messages, body)

    litellm_messages = [m.model_dump() for m in messages]

    _apply_image_attachment(litellm_messages, body)

    return litellm_messages, active_model, sources


@router.post("", response_model=ChatResponse)
async def chat(body: ChatRequest, user: User = Depends(get_current_user)) -> ChatResponse:
    litellm_messages, active_model, _ = await _build_messages(body, user.email, user.name)
    result = await llm.chat_completion(messages=litellm_messages, model=active_model, user_id=user.email)

    pool = get_pool()
    await pool.execute(
        "INSERT INTO usage_logs (user_email, model, input_tokens, output_tokens, cost_usd) VALUES ($1,$2,$3,$4,$5)",
        user.email, result.model, result.input_tokens, result.output_tokens, result.cost_usd,
    )
    return result


@router.post("/stream")
async def chat_stream(body: ChatRequest, user: User = Depends(get_current_user)):

    def _status(msg: str) -> str:
        return f"data: {json.dumps({'status': msg})}\n\n"

    async def generate():
        # ── 1. Model & systeemprompt ───────────────────────────────────────────
        system_text, active_model, is_agent = await _resolve_system_and_model(body)

        messages: list = [Message(role="system", content=system_text)] + [
            m for m in body.messages if m.role != "image"
        ]
        sources: list[dict] = []
        raw_query = _latest_user_query(body.messages)

        user_profile = await build_user_profile_context(user.email, user.name)
        if user_profile:
            _insert_context(messages, user_profile)

        # ── 2. Projectcontext ─────────────────────────────────────────────────
        if body.project_id:
            yield _status("Projectcontext laden...")
            project_context = await _build_project_context_message(body.project_id, user.email)
            if project_context:
                messages.insert(1, project_context)

        # ── 3. Zoeken ─────────────────────────────────────────────────────────
        if body.deep_search or body.use_web_search:
            # Verheldering vóór search: alleen als dit het eerste gebruikersbericht is
            if _web_research.is_large_data_request(raw_query):
                clarification = _web_research.build_large_data_scope_message(raw_query)
                for chunk in clarification.split(" "):
                    yield f"data: {json.dumps({'content': chunk + ' '})}\n\n"
                yield f"data: {json.dumps({'done': True, 'model': active_model, 'input_tokens': 0, 'output_tokens': 0, 'cost_usd': 0, 'sources': [], 'files': []})}\n\n"
                return

            is_first_message = sum(1 for m in body.messages if m.role == "user") == 1
            if is_first_message:
                yield _status("Verzoek analyseren...")
                clarification = await _web_research.check_clarification(raw_query)
                if clarification:
                    for chunk in clarification.split(" "):
                        yield f"data: {json.dumps({'content': chunk + ' '})}\n\n"
                    yield f"data: {json.dumps({'done': True, 'model': active_model, 'input_tokens': 0, 'output_tokens': 0, 'cost_usd': 0, 'sources': [], 'files': []})}\n\n"
                    return

        if body.deep_search:
            yield _status("Zoekopdrachten genereren...")
            result_mode = _web_research.is_result_query(raw_query)
            queries, use_news = await _web_research.generate_sub_queries(
                raw_query,
                n=5 if result_mode else 3,
                result_mode=result_mode,
            )
            yield f"data: {json.dumps({'search_queries': queries})}\n\n"
            mode = "nieuwsartikelen" if use_news else "webpagina's"
            yield _status(f"{len(queries)} zoekopdrachten uitvoeren via {mode}...")
            results, tavily_answer = await _web_research.run_parallel_search(
                queries,
                use_news=use_news,
                max_results_per_query=5 if result_mode else 3,
                top_n=10 if result_mode else 6,
                min_score=0.35 if result_mode else 0.5,
            )
            if results:
                yield _status("Volledige pagina-inhoud ophalen...")
                all_urls = [r["url"] for r in results]
                full_contents = await _web_research.extract_full_content(all_urls)
                for r in results:
                    if r["url"] in full_contents:
                        r["content"] = full_contents[r["url"]][:10000 if result_mode else 8000]
            if results or tavily_answer:
                sources = results
                yield _status("Resultaten verwerken...")
                numbered = "\n\n".join(
                    f"[{i + 1}] {r['title']}\nURL: {r['url']}\n{r['content']}"
                    for i, r in enumerate(results[:10 if result_mode else 6])
                )
                context_parts = []
                if tavily_answer:
                    context_parts.append(f"Samenvatting van zoekresultaten (door Tavily AI):\n{tavily_answer}")
                if numbered:
                    context_parts.append(f"Volledige bronnen:\n\n{numbered}")
                messages.insert(1, Message(
                    role="system",
                    content=(
                        "Deep search is actief en heeft de volgende actuele webresultaten opgehaald. "
                        "Gebruik de Tavily-samenvatting EN de bronnen samen voor een zo volledig mogelijk antwoord. "
                        "Verwijs naar bronnen met [1], [2] etc. "
                        "Zeg NIET dat de gebruiker web search of deep search moet inschakelen — dat is al gedaan. "
                        "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                        + "\n\n".join(context_parts)
                        + _search_answer_rules(raw_query)
                    ),
                ))
            else:
                messages.insert(1, Message(
                    role="system",
                    content=(
                        "Deep search is actief maar leverde geen resultaten op. "
                        "Beantwoord op basis van je eigen kennis en geef aan dat je geen actuele bronnen hebt gevonden."
                    ),
                ))

        elif body.use_web_search:
            yield _status("Zoekopdracht optimaliseren...")
            rewritten = await _web_research.rewrite_query(raw_query)
            yield _status(f'Zoeken: "{rewritten}"...')
            results, tavily_answer = await _web_research.web_search(rewritten)
            if results and (body.use_code_interpreter or _web_research.is_result_query(raw_query)):
                yield _status("Volledige pagina-inhoud ophalen...")
                await _hydrate_result_pages(results, 4 if _web_research.is_result_query(raw_query) else 3)
            if results or tavily_answer:
                sources = results
                yield _status("Resultaten verwerken...")
                context_parts = []
                if tavily_answer:
                    context_parts.append(f"Samenvatting: {tavily_answer}")
                context_parts.append("\n\n".join(f"[{r['title']}]({r['url']})\n{r['content']}" for r in results))
                messages.insert(1, Message(
                    role="system",
                    content=(
                        "Web zoeken is actief en heeft de volgende actuele resultaten opgehaald. "
                        "Gebruik ze als primaire bron en verwijs naar de URL's waar relevant. "
                        "Zeg NIET dat de gebruiker web search moet inschakelen — dat is al gedaan. "
                        "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                        + "\n\n".join(context_parts)
                        + _search_answer_rules(raw_query)
                    ),
                ))
            else:
                messages.insert(1, Message(
                    role="system",
                    content="Web zoeken is actief maar leverde geen resultaten op. Beantwoord op basis van je eigen kennis.",
                ))

        # ── 4. Kennisbank (RAG) ───────────────────────────────────────────────
        if body.use_rag:
            yield _status("Kennisbank doorzoeken...")
            chunks = await _knowledge.search(raw_query, collection=body.rag_collection)
            _add_rag_context(messages, chunks)

        # ── 5. Bijlagen ───────────────────────────────────────────────────────
        _add_attachment_context(messages, body)

        # Code interpreter: voeg expliciete instructie toe zodat LLM de tool gebruikt
        if body.use_code_interpreter:
            messages.insert(1, Message(
                role="system",
                content=(
                    "De code-interpreter is actief. Je hebt de run_python tool beschikbaar. "
                    "Als de gebruiker vraagt om een bestand te genereren (Excel, Word, PDF, grafiek, CSV etc.), "
                    "gebruik dan VERPLICHT de run_python tool — ook als je al webresultaten of andere context hebt. "
                    "Gebruik die zoekresultaten juist als input voor je Python code: verwerk ALLE gevonden data, "
                    "niet slechts een selectie of wat je uit training weet. "
                    "Als er 30 wedstrijden in de zoekresultaten staan, zet dan alle 30 in het bestand. "
                    "Schrijf nooit dat je geen bestanden kunt maken — maak ze met de tool."
                ),
            ))

        litellm_messages = [m.model_dump() for m in messages]

        _apply_image_attachment(litellm_messages, body)

        # ── 6. Agent-loop (als GPT een agent is) ─────────────────────────────
        if is_agent:
            yield _status("Nadenken...")
            agent_msgs = litellm_messages.copy()
            total_input = 0
            total_output = 0

            for _ in range(8):
                resp = await acompletion(
                    model=active_model,
                    messages=agent_msgs,
                    tools=AGENT_TOOLS,
                    tool_choice="auto",
                    metadata={"user_id": user.email},
                )
                choice = resp.choices[0]
                if resp.usage:
                    total_input += resp.usage.prompt_tokens or 0
                    total_output += resp.usage.completion_tokens or 0

                if choice.finish_reason == "tool_calls" and choice.message.tool_calls:
                    agent_msgs.append({
                        "role": "assistant",
                        "content": choice.message.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                            }
                            for tc in choice.message.tool_calls
                        ],
                    })
                    for tc in choice.message.tool_calls:
                        name = tc.function.name
                        try:
                            args = json.loads(tc.function.arguments)
                        except Exception:
                            args = {}
                        yield f"data: {json.dumps({'agent_tool_start': name, 'args': args})}\n\n"
                        tool_output = await _execute_agent_tool(name, args)
                        yield f"data: {json.dumps({'agent_tool_done': name, 'preview': tool_output[:400]})}\n\n"
                        agent_msgs.append({
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": tool_output,
                        })
                else:
                    content = choice.message.content or ""
                    if content:
                        yield f"data: {json.dumps({'content': content})}\n\n"
                    try:
                        agent_cost = float(completion_cost(completion_response=resp))
                    except Exception:
                        agent_cost = 0.0
                    pool = get_pool()
                    await pool.execute(
                        "INSERT INTO usage_logs (user_email, model, input_tokens, output_tokens, cost_usd) VALUES ($1,$2,$3,$4,$5)",
                        user.email, active_model, total_input, total_output, agent_cost,
                    )
                    yield f"data: {json.dumps({'done': True, 'model': active_model, 'input_tokens': total_input, 'output_tokens': total_output, 'cost_usd': agent_cost, 'sources': [], 'files': []})}\n\n"
                    return

            yield f"data: {json.dumps({'content': 'Maximaal aantal stappen bereikt.'})}\n\n"
            yield f"data: {json.dumps({'done': True, 'model': active_model, 'input_tokens': total_input, 'output_tokens': total_output, 'cost_usd': 0.0, 'sources': [], 'files': []})}\n\n"
            return

        # ── 7. Code interpreter (tool loop) ──────────────────────────────────
        generated_files: list[dict] = []

        if body.use_code_interpreter:
            # Controleer of de sandbox bereikbaar is vóór de LLM-call
            try:
                async with httpx.AsyncClient(timeout=3) as _c:
                    await _c.get(f"{settings.code_runner_url}/health")
            except Exception:
                yield f"data: {json.dumps({'error': 'Code-runner is niet bereikbaar. Start de container met: docker compose up code-runner -d'})}\n\n"
                return

            yield _status("Code schrijven...")
            try:
                tool_response = await acompletion(
                    model=active_model,
                    messages=litellm_messages,
                    tools=[PYTHON_TOOL],
                    tool_choice="auto",
                )
                choice = tool_response.choices[0]

                if choice.finish_reason == "tool_calls" and choice.message.tool_calls:
                    tool_call = choice.message.tool_calls[0]
                    code = json.loads(tool_call.function.arguments).get("code", "")

                    yield f"data: {json.dumps({'tool_call': {'name': 'run_python', 'code': code}})}\n\n"
                    yield _status("Python code uitvoeren...")

                    result = await code_runner.run_python(code)
                    generated_files = result.get("files", [])
                    stdout = result.get("stdout", "")
                    stderr = result.get("stderr", "")

                    tool_result_text = stdout or "(geen output)"
                    if stderr:
                        tool_result_text += f"\n\nFout:\n{stderr}"
                    if generated_files:
                        names = [f["name"] for f in generated_files]
                        tool_result_text += f"\n\nGegenereerde bestanden: {', '.join(names)}"

                    yield f"data: {json.dumps({'tool_result': {'stdout': stdout, 'stderr': stderr, 'files': [f['name'] for f in generated_files]}})}\n\n"
                    yield _status("Antwoord formuleren...")

                    # Voeg tool call + resultaat toe aan berichten voor de finale LLM call
                    assistant_tool_msg = {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": tool_call.id,
                                "type": "function",
                                "function": {
                                    "name": "run_python",
                                    "arguments": tool_call.function.arguments,
                                },
                            }
                        ],
                    }
                    tool_result_msg = {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result_text,
                    }
                    litellm_messages = litellm_messages + [assistant_tool_msg, tool_result_msg]
                else:
                    # LLM besloot geen code te schrijven — gewoon streamen
                    yield _status("Antwoord genereren...")
            except Exception as e:
                yield f"data: {json.dumps({'error': f'Code interpreter fout: {e}'})}\n\n"
                return
        else:
            yield _status("Antwoord genereren...")

        # ── 7. LLM streamen ───────────────────────────────────────────────────
        input_tokens = 0
        output_tokens = 0
        final_model = active_model
        cost_usd = 0.0

        try:
            async for chunk in llm.stream_chat_completion(litellm_messages, active_model, user.email):
                if "done" in chunk:
                    input_tokens = chunk["input_tokens"]
                    output_tokens = chunk["output_tokens"]
                    final_model = chunk["model"]
                    cost_usd = chunk["cost_usd"]
                elif "content" in chunk:
                    yield f"data: {json.dumps({'content': chunk['content']})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
            return

        pool = get_pool()
        await pool.execute(
            "INSERT INTO usage_logs (user_email, model, input_tokens, output_tokens, cost_usd) VALUES ($1,$2,$3,$4,$5)",
            user.email, final_model, input_tokens, output_tokens, cost_usd,
        )

        yield f"data: {json.dumps({'done': True, 'model': final_model, 'input_tokens': input_tokens, 'output_tokens': output_tokens, 'cost_usd': cost_usd, 'sources': sources, 'files': generated_files})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

import json
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from auth import get_current_user
from models.chat import ChatRequest, ChatResponse, Message
from models.user import User
from routers.gpts import get_gpt_instructions
from services import llm, rag, search
from services.db import get_pool

router = APIRouter(prefix="/chat", tags=["chat"])

SYSTEM_PROMPT = """Je bent de AI-assistent van bind (mens, omgeving, ingenieurs).
Je helpt medewerkers met vragen over projecten, documenten en werkzaamheden.
Antwoord altijd in het Nederlands, tenzij de gebruiker een andere taal gebruikt.
Wees bondig en to-the-point. Spreek collega's aan met 'je', 'jij' of bindiaan. Je heet bind ai.
Als je de vraag niet weet, zeg dan dat je het niet weet en geef geen antwoord.

Als een gebruiker vraagt om iets op te zoeken of actuele informatie wil en er staan GEEN webresultaten in je context, wijs hen dan op de "Web zoeken"-toggle of "Deep search"-knop in de interface."""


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


async def _build_messages(body: ChatRequest, user_email: str) -> tuple[list, str, list[dict]]:
    """Shared message pipeline. Returns (litellm_messages, active_model, sources)."""
    active_model = body.model
    if body.gpt_id:
        gpt = await get_gpt_instructions(body.gpt_id)
        if gpt:
            system_text, gpt_model = gpt
            active_model = gpt_model
        else:
            system_text = SYSTEM_PROMPT
    else:
        system_text = SYSTEM_PROMPT

    messages: list = [Message(role="system", content=system_text)] + [m for m in body.messages if m.role != "image"]
    sources: list[dict] = []

    if body.project_id:
        proj_prompt, proj_files = await _load_project_context(body.project_id, user_email)
        parts: list[str] = []
        if proj_prompt and proj_prompt.strip():
            parts.append(proj_prompt.strip())
        if proj_files:
            parts.append("Projectdocumenten:\n\n" + "\n\n---\n\n".join(proj_files))
        if parts:
            messages.insert(1, Message(role="system", content="\n\n".join(parts)))

    raw_query = next((m.content for m in reversed(body.messages) if m.role == "user"), "")

    if body.deep_search:
        results = await search.deep_search(raw_query)
        if results:
            sources = results
            numbered = "\n\n".join(
                f"[{i + 1}] {r['title']}\nURL: {r['url']}\n{r['content']}"
                for i, r in enumerate(results[:6])
            )
            messages.insert(1, Message(
                role="system",
                content=(
                    "Deep search is actief en heeft de volgende actuele webresultaten opgehaald. "
                    "Schrijf een uitgebreid, goed gestructureerd antwoord op basis hiervan. "
                    "Verwijs naar bronnen met [1], [2] etc. "
                    "Zeg NIET dat de gebruiker web search of deep search moet inschakelen — dat is al gedaan. "
                    "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                    f"Bronnen:\n\n{numbered}"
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
        rewritten = await search.rewrite_query(raw_query)
        results = await search.web_search(rewritten)
        if results:
            sources = results
            context = "\n\n".join(f"[{r['title']}]({r['url']})\n{r['content']}" for r in results)
            messages.insert(1, Message(
                role="system",
                content=(
                    "Web zoeken is actief en heeft de volgende actuele resultaten opgehaald. "
                    "Gebruik ze als primaire bron en verwijs naar de URL's waar relevant. "
                    "Zeg NIET dat de gebruiker web search moet inschakelen — dat is al gedaan. "
                    "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                    f"Webresultaten:\n\n{context}"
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
        chunks = await rag.search(raw_query, collection=body.rag_collection)
        if chunks:
            context = "\n\n".join(f"[{c.source}]\n{c.content}" for c in chunks)
            messages.insert(1, Message(
                role="system",
                content=f"Gebruik de onderstaande kennisbank-fragmenten als context:\n\n{context}",
            ))

    if body.attachment_text:
        messages.insert(1, Message(
            role="system",
            content=f"De gebruiker heeft het volgende document bijgevoegd ({body.attachment_name}):\n\n{body.attachment_text}",
        ))

    litellm_messages = [m.model_dump() for m in messages]

    if body.attachment_image:
        for i in range(len(litellm_messages) - 1, -1, -1):
            if litellm_messages[i]["role"] == "user":
                litellm_messages[i]["content"] = [
                    {"type": "text", "text": litellm_messages[i]["content"]},
                    {"type": "image_url", "image_url": {"url": f"data:{body.attachment_mime};base64,{body.attachment_image}"}},
                ]
                break

    return litellm_messages, active_model, sources


@router.post("", response_model=ChatResponse)
async def chat(body: ChatRequest, user: User = Depends(get_current_user)) -> ChatResponse:
    litellm_messages, active_model, _ = await _build_messages(body, user.email)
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
        active_model = body.model
        if body.gpt_id:
            gpt = await get_gpt_instructions(body.gpt_id)
            if gpt:
                system_text, active_model = gpt
            else:
                system_text = SYSTEM_PROMPT
        else:
            system_text = SYSTEM_PROMPT

        messages: list = [Message(role="system", content=system_text)] + [
            m for m in body.messages if m.role != "image"
        ]
        sources: list[dict] = []
        raw_query = next((m.content for m in reversed(body.messages) if m.role == "user"), "")

        # ── 2. Projectcontext ─────────────────────────────────────────────────
        if body.project_id:
            yield _status("Projectcontext laden...")
            proj_prompt, proj_files = await _load_project_context(body.project_id, user.email)
            parts: list[str] = []
            if proj_prompt and proj_prompt.strip():
                parts.append(proj_prompt.strip())
            if proj_files:
                parts.append("Projectdocumenten:\n\n" + "\n\n---\n\n".join(proj_files))
            if parts:
                messages.insert(1, Message(role="system", content="\n\n".join(parts)))

        # ── 3. Zoeken ─────────────────────────────────────────────────────────
        if body.deep_search:
            yield _status("Zoekopdrachten genereren...")
            queries, use_news = await search.generate_sub_queries(raw_query)
            mode = "nieuwsartikelen" if use_news else "webpagina's"
            yield _status(f"{len(queries)} zoekopdrachten uitvoeren via {mode}...")
            results = await search.run_parallel_search(queries, use_news=use_news)
            if results:
                sources = results
                yield _status("Resultaten verwerken...")
                numbered = "\n\n".join(
                    f"[{i + 1}] {r['title']}\nURL: {r['url']}\n{r['content']}"
                    for i, r in enumerate(results[:6])
                )
                messages.insert(1, Message(
                    role="system",
                    content=(
                        "Deep search is actief en heeft de volgende actuele webresultaten opgehaald. "
                        "Schrijf een uitgebreid, goed gestructureerd antwoord op basis hiervan. "
                        "Verwijs naar bronnen met [1], [2] etc. "
                        "Zeg NIET dat de gebruiker web search of deep search moet inschakelen — dat is al gedaan. "
                        "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                        f"Bronnen:\n\n{numbered}"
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
            rewritten = await search.rewrite_query(raw_query)
            yield _status(f'Zoeken: "{rewritten}"...')
            results = await search.web_search(rewritten)
            if results:
                sources = results
                yield _status("Resultaten verwerken...")
                context = "\n\n".join(f"[{r['title']}]({r['url']})\n{r['content']}" for r in results)
                messages.insert(1, Message(
                    role="system",
                    content=(
                        "Web zoeken is actief en heeft de volgende actuele resultaten opgehaald. "
                        "Gebruik ze als primaire bron en verwijs naar de URL's waar relevant. "
                        "Zeg NIET dat de gebruiker web search moet inschakelen — dat is al gedaan. "
                        "De bronnenlijst wordt automatisch getoond — noem ze niet opnieuw aan het einde.\n\n"
                        f"Webresultaten:\n\n{context}"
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
            chunks = await rag.search(raw_query, collection=body.rag_collection)
            if chunks:
                context = "\n\n".join(f"[{c.source}]\n{c.content}" for c in chunks)
                messages.insert(1, Message(
                    role="system",
                    content=f"Gebruik de onderstaande kennisbank-fragmenten als context:\n\n{context}",
                ))

        # ── 5. Bijlagen ───────────────────────────────────────────────────────
        if body.attachment_text:
            messages.insert(1, Message(
                role="system",
                content=f"De gebruiker heeft het volgende document bijgevoegd ({body.attachment_name}):\n\n{body.attachment_text}",
            ))

        litellm_messages = [m.model_dump() for m in messages]

        if body.attachment_image:
            for i in range(len(litellm_messages) - 1, -1, -1):
                if litellm_messages[i]["role"] == "user":
                    litellm_messages[i]["content"] = [
                        {"type": "text", "text": litellm_messages[i]["content"]},
                        {"type": "image_url", "image_url": {"url": f"data:{body.attachment_mime};base64,{body.attachment_image}"}},
                    ]
                    break

        # ── 6. LLM streamen ───────────────────────────────────────────────────
        yield _status("Antwoord genereren...")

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

        yield f"data: {json.dumps({'done': True, 'model': final_model, 'input_tokens': input_tokens, 'output_tokens': output_tokens, 'cost_usd': cost_usd, 'sources': sources})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

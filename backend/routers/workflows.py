import json
import uuid
from typing import Any, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from litellm import acompletion
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from services.db import get_pool
from services.domains.knowledge import KnowledgeDomain

_knowledge = KnowledgeDomain()

router = APIRouter(prefix="/workflows", tags=["workflows"])


class WorkflowInputDef(BaseModel):
    key: str
    label: str
    type: str = "text"  # "text" | "file"


class WorkflowStepIn(BaseModel):
    name: str = ""
    system_prompt: str = ""
    tools: list[str] = []
    context_files: list[dict[str, str]] = []


class WorkflowIn(BaseModel):
    name: str
    description: str | None = None
    color: str = "#2563eb"
    is_shared: bool = True
    inputs: list[WorkflowInputDef] = []
    steps: list[WorkflowStepIn] = []


class RunRequest(BaseModel):
    inputs: dict[str, str] = {}
    model: str = "gpt-4o"


def _parse_json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _row_to_out(r: Any) -> dict:
    return {
        "id": str(r["id"]),
        "creator_email": r["creator_email"],
        "name": r["name"],
        "description": r["description"],
        "color": r["color"],
        "is_shared": r["is_shared"],
        "inputs": _parse_json(r["inputs"]),
        "created_at": r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
    }


def _step_to_dict(s: Any) -> dict:
    return {
        "id": str(s["id"]),
        "name": s["name"],
        "system_prompt": s["system_prompt"],
        "tools": _parse_json(s["tools"]),
        "context_files": _parse_json(s["context_files"]),
    }


async def _save_steps(conn: Any, workflow_id: uuid.UUID, steps: list[WorkflowStepIn]) -> list:
    result = []
    for i, step in enumerate(steps):
        row = await conn.fetchrow(
            """INSERT INTO workflow_steps (workflow_id, position, name, system_prompt, tools, context_files)
               VALUES ($1, $2, $3, $4, $5, $6) RETURNING *""",
            workflow_id, i, step.name, step.system_prompt,
            json.dumps(step.tools), json.dumps(step.context_files),
        )
        result.append(row)
    return result


@router.get("")
async def list_workflows(user: User = Depends(get_current_user)) -> list[dict]:
    pool = get_pool()
    rows = await pool.fetch(
        "SELECT * FROM workflows WHERE is_shared=true OR creator_email=$1 ORDER BY created_at DESC",
        user.email,
    )
    return [_row_to_out(r) for r in rows]


@router.post("")
async def create_workflow(body: WorkflowIn, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """INSERT INTO workflows (creator_email, name, description, color, is_shared, inputs)
                   VALUES ($1, $2, $3, $4, $5, $6) RETURNING *""",
                user.email, body.name, body.description, body.color, body.is_shared,
                json.dumps([i.model_dump() for i in body.inputs]),
            )
            steps = await _save_steps(conn, row["id"], body.steps)
    d = _row_to_out(row)
    d["steps"] = [_step_to_dict(s) for s in steps]
    return d


@router.get("/{workflow_id}")
async def get_workflow(workflow_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM workflows WHERE id=$1 AND (is_shared=true OR creator_email=$2)",
        uuid.UUID(workflow_id), user.email,
    )
    if not row:
        raise HTTPException(404, "Workflow niet gevonden")
    steps = await pool.fetch(
        "SELECT * FROM workflow_steps WHERE workflow_id=$1 ORDER BY position ASC",
        uuid.UUID(workflow_id),
    )
    d = _row_to_out(row)
    d["steps"] = [_step_to_dict(s) for s in steps]
    return d


@router.patch("/{workflow_id}")
async def update_workflow(
    workflow_id: str, body: WorkflowIn, user: User = Depends(get_current_user)
) -> dict:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """UPDATE workflows
                   SET name=$1, description=$2, color=$3, is_shared=$4, inputs=$5
                   WHERE id=$6 AND creator_email=$7 RETURNING *""",
                body.name, body.description, body.color, body.is_shared,
                json.dumps([i.model_dump() for i in body.inputs]),
                uuid.UUID(workflow_id), user.email,
            )
            if not row:
                raise HTTPException(403, "Niet toegestaan of niet gevonden")
            await conn.execute(
                "DELETE FROM workflow_steps WHERE workflow_id=$1", uuid.UUID(workflow_id)
            )
            steps = await _save_steps(conn, uuid.UUID(workflow_id), body.steps)
    d = _row_to_out(row)
    d["steps"] = [_step_to_dict(s) for s in steps]
    return d


@router.delete("/{workflow_id}")
async def delete_workflow(workflow_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    await pool.execute(
        "DELETE FROM workflows WHERE id=$1 AND creator_email=$2",
        uuid.UUID(workflow_id), user.email,
    )
    return {"deleted": workflow_id}


@router.post("/{workflow_id}/run")
async def run_workflow(
    workflow_id: str, body: RunRequest, user: User = Depends(get_current_user)
) -> StreamingResponse:
    pool = get_pool()
    wf_row = await pool.fetchrow(
        "SELECT * FROM workflows WHERE id=$1 AND (is_shared=true OR creator_email=$2)",
        uuid.UUID(workflow_id), user.email,
    )
    if not wf_row:
        raise HTTPException(404, "Workflow niet gevonden")

    steps = await pool.fetch(
        "SELECT * FROM workflow_steps WHERE workflow_id=$1 ORDER BY position ASC",
        uuid.UUID(workflow_id),
    )
    if not steps:
        raise HTTPException(400, "Workflow heeft geen stappen")

    input_defs = {d["key"]: d["label"] for d in _parse_json(wf_row["inputs"])}
    context_parts = [
        f"**{input_defs.get(k, k)}**:\n{v}" for k, v in body.inputs.items() if v.strip()
    ]
    user_context = "\n\n".join(context_parts) if context_parts else ""

    async def generate() -> AsyncGenerator[str, None]:
        accumulated: list[str] = []
        total = len(steps)

        for i, step in enumerate(steps, 1):
            tools = _parse_json(step["tools"])
            context_files = _parse_json(step["context_files"])

            yield f"data: {json.dumps({'step_start': i, 'name': step['name'], 'total': total})}\n\n"

            system_parts: list[str] = [step["system_prompt"]]

            for cf in context_files:
                system_parts.append(f"\n\n---\nBestand: {cf.get('filename', '')}\n{cf.get('content', '')}")

            if accumulated:
                prev = "\n\n".join(f"Stap {j + 1}:\n{out}" for j, out in enumerate(accumulated))
                system_parts.append(f"\n\n---\nVorige stappen:\n{prev}")

            if "rag" in tools and user_context:
                try:
                    results = await _knowledge.search(user_context[:400], collection="BindKennisbank", limit=3)
                    if results:
                        chunks = "\n\n".join(f"[{r.source}] {r.content}" for r in results)
                        system_parts.append(f"\n\n---\nKennisbank:\n{chunks}")
                except Exception:
                    pass

            messages = [
                {"role": "system", "content": "".join(system_parts)},
                {"role": "user", "content": user_context or "Voer de taak uit."},
            ]

            step_output = ""
            try:
                resp = await acompletion(
                    model=body.model,
                    messages=messages,
                    stream=True,
                    metadata={"user_id": user.email},
                )
                async for chunk in resp:
                    delta = chunk.choices[0].delta.content
                    if delta:
                        step_output += delta
                        yield f"data: {json.dumps({'content': delta})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
                return

            accumulated.append(step_output)
            yield f"data: {json.dumps({'step_done': i})}\n\n"

        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")

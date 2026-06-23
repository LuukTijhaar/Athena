import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from litellm import acompletion
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from services import app_settings
from services.db import get_pool

router = APIRouter(prefix="/conversations", tags=["conversations"])


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    model: str | None
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    title: str
    project_id: str | None
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class SaveRequest(BaseModel):
    conversation_id: str | None = None
    title: str = "Nieuw gesprek"
    messages: list[dict]
    model: str | None = None
    project_id: str | None = None


def _same_message(a: dict, b) -> bool:
    return a.get("role") == b["role"] and a.get("content") == b["content"]


async def _assert_project_access(conn, project_id: uuid.UUID, user: User) -> None:
    row = await conn.fetchrow(
        "SELECT id FROM projects WHERE id=$1 AND tenant_id=$2 AND user_email=$3",
        project_id, user.tenant_id, user.email,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Project niet gevonden")


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    project_id: str | None = None,
    user: User = Depends(get_current_user),
) -> list[ConversationOut]:
    pool = get_pool()
    if project_id:
        rows = await pool.fetch(
            """
            SELECT id, title, project_id, created_at, updated_at
            FROM conversations
            WHERE tenant_id=$1 AND user_email=$2 AND project_id=$3
            ORDER BY updated_at DESC LIMIT 50
            """,
            user.tenant_id, user.email, uuid.UUID(project_id),
        )
    else:
        rows = await pool.fetch(
            """
            SELECT id, title, project_id, created_at, updated_at
            FROM conversations
            WHERE tenant_id=$1 AND user_email=$2
            ORDER BY updated_at DESC LIMIT 50
            """,
            user.tenant_id, user.email,
        )
    return [ConversationOut(id=str(r["id"]), title=r["title"], project_id=str(r["project_id"]) if r["project_id"] else None, created_at=r["created_at"], updated_at=r["updated_at"]) for r in rows]


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: str, user: User = Depends(get_current_user)) -> ConversationDetail:
    pool = get_pool()
    conv = await pool.fetchrow(
        """
        SELECT id, title, project_id, created_at, updated_at
        FROM conversations
        WHERE id=$1 AND tenant_id=$2 AND user_email=$3
        """,
        uuid.UUID(conversation_id), user.tenant_id, user.email,
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Gesprek niet gevonden")

    msgs = await pool.fetch(
        "SELECT id, role, content, model, created_at FROM messages WHERE conversation_id=$1 ORDER BY created_at ASC",
        uuid.UUID(conversation_id),
    )
    return ConversationDetail(
        id=str(conv["id"]),
        title=conv["title"],
        project_id=str(conv["project_id"]) if conv["project_id"] else None,
        created_at=conv["created_at"],
        updated_at=conv["updated_at"],
        messages=[MessageOut(id=str(m["id"]), role=m["role"], content=m["content"], model=m["model"], created_at=m["created_at"]) for m in msgs],
    )


@router.post("", response_model=ConversationOut)
async def save_conversation(body: SaveRequest, user: User = Depends(get_current_user)) -> ConversationOut:
    pool = get_pool()
    async with pool.acquire() as conn:
        project_uuid = uuid.UUID(body.project_id) if body.project_id else None
        async with conn.transaction():
            if project_uuid:
                await _assert_project_access(conn, project_uuid, user)
            if body.conversation_id:
                conv_id = uuid.UUID(body.conversation_id)
                existing_conv = await conn.fetchrow(
                    "SELECT id FROM conversations WHERE id=$1 AND tenant_id=$2 AND user_email=$3",
                    conv_id, user.tenant_id, user.email,
                )
                if not existing_conv:
                    raise HTTPException(status_code=404, detail="Gesprek niet gevonden")
                await conn.execute(
                    """
                    UPDATE conversations
                    SET title=$1, project_id=$2, updated_at=now()
                    WHERE id=$3 AND tenant_id=$4 AND user_email=$5
                    """,
                    body.title, project_uuid, conv_id, user.tenant_id, user.email,
                )
                existing_messages = await conn.fetch(
                    "SELECT role, content FROM messages WHERE conversation_id=$1 ORDER BY created_at ASC",
                    conv_id,
                )
            else:
                row = await conn.fetchrow(
                    """
                    INSERT INTO conversations (tenant_id, user_email, title, project_id)
                    VALUES ($1, $2, $3, $4) RETURNING id
                    """,
                    user.tenant_id, user.email, body.title, project_uuid,
                )
                conv_id = row["id"]
                existing_messages = []

            append_only = (
                len(body.messages) >= len(existing_messages)
                and all(_same_message(body.messages[i], existing_messages[i]) for i in range(len(existing_messages)))
            )

            if append_only:
                messages_to_insert = body.messages[len(existing_messages):]
            else:
                await conn.execute("DELETE FROM messages WHERE conversation_id=$1", conv_id)
                messages_to_insert = body.messages

            if messages_to_insert:
                await conn.executemany(
                    "INSERT INTO messages (conversation_id, role, content, model) VALUES ($1, $2, $3, $4)",
                    [(conv_id, msg["role"], msg["content"], body.model) for msg in messages_to_insert],
                )

    row = await pool.fetchrow(
        """
        SELECT id, title, project_id, created_at, updated_at
        FROM conversations
        WHERE id=$1 AND tenant_id=$2 AND user_email=$3
        """,
        conv_id, user.tenant_id, user.email,
    )
    return ConversationOut(id=str(row["id"]), title=row["title"], project_id=str(row["project_id"]) if row["project_id"] else None, created_at=row["created_at"], updated_at=row["updated_at"])


@router.post("/{conversation_id}/generate-title", response_model=ConversationOut)
async def generate_title(
    conversation_id: str,
    user: User = Depends(get_current_user),
) -> ConversationOut:
    pool = get_pool()
    conv = await pool.fetchrow(
        """
        SELECT id, title, project_id, created_at, updated_at
        FROM conversations
        WHERE id=$1 AND tenant_id=$2 AND user_email=$3
        """,
        uuid.UUID(conversation_id), user.tenant_id, user.email,
    )
    if not conv:
        raise HTTPException(404, "Gesprek niet gevonden")

    msgs = await pool.fetch(
        "SELECT role, content FROM messages WHERE conversation_id=$1 ORDER BY created_at ASC LIMIT 4",
        uuid.UUID(conversation_id),
    )
    if not msgs:
        raise HTTPException(400, "Geen berichten om titel van te genereren")

    first_user = next((m["content"] for m in msgs if m["role"] == "user"), None)
    if not first_user:
        raise HTTPException(400, "Geen gebruikersbericht gevonden")

    model = await app_settings.get("query_model")
    try:
        resp = await acompletion(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Maak een titel van maximaal 5 woorden voor dit gesprek. "
                        "Gebruik geen aanhalingstekens, punt of hoofdletters aan het begin. "
                        "Geef alleen de titel terug, niets anders."
                    ),
                },
                {"role": "user", "content": first_user[:500]},
            ],
            max_tokens=20,
            temperature=0.3,
        )
        title = resp.choices[0].message.content.strip().strip('"').strip("'")
        title = title[:60] if title else conv["title"]
    except Exception:
        title = first_user[:50]

    await pool.execute(
        "UPDATE conversations SET title=$1, updated_at=now() WHERE id=$2 AND tenant_id=$3 AND user_email=$4",
        title, uuid.UUID(conversation_id), user.tenant_id, user.email,
    )
    row = await pool.fetchrow(
        """
        SELECT id, title, project_id, created_at, updated_at
        FROM conversations
        WHERE id=$1 AND tenant_id=$2 AND user_email=$3
        """,
        uuid.UUID(conversation_id), user.tenant_id, user.email,
    )
    return ConversationOut(
        id=str(row["id"]), title=row["title"],
        project_id=str(row["project_id"]) if row["project_id"] else None,
        created_at=row["created_at"], updated_at=row["updated_at"],
    )


class FeedbackRequest(BaseModel):
    rating: int  # 1 of -1


@router.post("/{conversation_id}/messages/{message_id}/feedback")
async def submit_feedback(
    conversation_id: str,
    message_id: str,
    body: FeedbackRequest,
    user: User = Depends(get_current_user),
) -> dict:
    if body.rating not in (1, -1):
        raise HTTPException(422, "rating moet 1 of -1 zijn")
    pool = get_pool()
    # zeker stellen dat het bericht bij een gesprek van deze gebruiker hoort
    row = await pool.fetchrow(
        """
        SELECT m.id FROM messages m
        JOIN conversations c ON c.id = m.conversation_id
        WHERE m.id=$1 AND c.id=$2 AND c.user_email=$3 AND c.tenant_id=$4
        """,
        uuid.UUID(message_id), uuid.UUID(conversation_id), user.email, user.tenant_id,
    )
    if not row:
        raise HTTPException(404, "Bericht niet gevonden")
    await pool.execute(
        """
        INSERT INTO message_feedback (tenant_id, message_id, user_email, rating)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (message_id, user_email)
        DO UPDATE SET rating=EXCLUDED.rating, created_at=now()
        """,
        user.tenant_id, uuid.UUID(message_id), user.email, body.rating,
    )
    return {"ok": True}


@router.delete("/{conversation_id}")
async def delete_conversation(conversation_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    await pool.execute(
        "DELETE FROM conversations WHERE id=$1 AND tenant_id=$2 AND user_email=$3",
        uuid.UUID(conversation_id), user.tenant_id, user.email,
    )
    return {"deleted": conversation_id}

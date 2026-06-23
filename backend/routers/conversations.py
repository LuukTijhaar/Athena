import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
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


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    project_id: str | None = None,
    user: User = Depends(get_current_user),
) -> list[ConversationOut]:
    pool = get_pool()
    if project_id:
        rows = await pool.fetch(
            "SELECT id, title, project_id, created_at, updated_at FROM conversations WHERE user_email=$1 AND project_id=$2 ORDER BY updated_at DESC LIMIT 50",
            user.email, uuid.UUID(project_id),
        )
    else:
        rows = await pool.fetch(
            "SELECT id, title, project_id, created_at, updated_at FROM conversations WHERE user_email=$1 ORDER BY updated_at DESC LIMIT 50",
            user.email,
        )
    return [ConversationOut(id=str(r["id"]), title=r["title"], project_id=str(r["project_id"]) if r["project_id"] else None, created_at=r["created_at"], updated_at=r["updated_at"]) for r in rows]


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: str, user: User = Depends(get_current_user)) -> ConversationDetail:
    pool = get_pool()
    conv = await pool.fetchrow(
        "SELECT id, title, project_id, created_at, updated_at FROM conversations WHERE id=$1 AND user_email=$2",
        uuid.UUID(conversation_id), user.email,
    )
    if not conv:
        from fastapi import HTTPException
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
        if body.conversation_id:
            conv_id = uuid.UUID(body.conversation_id)
            await conn.execute(
                "UPDATE conversations SET title=$1, project_id=$2, updated_at=now() WHERE id=$3 AND user_email=$4",
                body.title, project_uuid, conv_id, user.email,
            )
        else:
            row = await conn.fetchrow(
                "INSERT INTO conversations (user_email, title, project_id) VALUES ($1, $2, $3) RETURNING id, title, project_id, created_at, updated_at",
                user.email, body.title, project_uuid,
            )
            conv_id = row["id"]

        async with conn.transaction():
            await conn.execute("DELETE FROM messages WHERE conversation_id=$1", conv_id)
            for msg in body.messages:
                await conn.execute(
                    "INSERT INTO messages (conversation_id, role, content, model) VALUES ($1, $2, $3, $4)",
                    conv_id, msg["role"], msg["content"], body.model,
                )

    row = await pool.fetchrow(
        "SELECT id, title, project_id, created_at, updated_at FROM conversations WHERE id=$1",
        conv_id,
    )
    return ConversationOut(id=str(row["id"]), title=row["title"], project_id=str(row["project_id"]) if row["project_id"] else None, created_at=row["created_at"], updated_at=row["updated_at"])


@router.delete("/{conversation_id}")
async def delete_conversation(conversation_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    await pool.execute(
        "DELETE FROM conversations WHERE id=$1 AND user_email=$2",
        uuid.UUID(conversation_id), user.email,
    )
    return {"deleted": conversation_id}

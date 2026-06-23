import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from services.db import get_pool

router = APIRouter(prefix="/gpts", tags=["gpts"])


class GptOut(BaseModel):
    id: str
    creator_email: str
    name: str
    description: str | None
    instructions: str
    model: str
    color: str
    is_shared: bool
    created_at: datetime


class GptCreate(BaseModel):
    name: str
    description: str | None = None
    instructions: str
    model: str = "gpt-4o"
    color: str = "#2563eb"
    is_shared: bool = True


class GptUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    instructions: str | None = None
    model: str | None = None
    color: str | None = None
    is_shared: bool | None = None


def _row(r) -> GptOut:
    return GptOut(
        id=str(r["id"]),
        creator_email=r["creator_email"],
        name=r["name"],
        description=r["description"],
        instructions=r["instructions"],
        model=r["model"],
        color=r["color"],
        is_shared=r["is_shared"],
        created_at=r["created_at"],
    )


@router.get("", response_model=list[GptOut])
async def list_gpts(user: User = Depends(get_current_user)) -> list[GptOut]:
    pool = get_pool()
    rows = await pool.fetch(
        "SELECT * FROM gpts WHERE is_shared=true OR creator_email=$1 ORDER BY created_at ASC",
        user.email,
    )
    return [_row(r) for r in rows]


@router.post("", response_model=GptOut)
async def create_gpt(body: GptCreate, user: User = Depends(get_current_user)) -> GptOut:
    pool = get_pool()
    row = await pool.fetchrow(
        """INSERT INTO gpts (creator_email, name, description, instructions, model, color, is_shared)
           VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *""",
        user.email, body.name.strip(), body.description, body.instructions.strip(),
        body.model, body.color, body.is_shared,
    )
    return _row(row)


@router.patch("/{gpt_id}", response_model=GptOut)
async def update_gpt(gpt_id: str, body: GptUpdate, user: User = Depends(get_current_user)) -> GptOut:
    pool = get_pool()
    gid = uuid.UUID(gpt_id)
    existing = await pool.fetchrow("SELECT * FROM gpts WHERE id=$1 AND creator_email=$2", gid, user.email)
    if not existing:
        raise HTTPException(404, "GPT niet gevonden of geen toegang")

    row = await pool.fetchrow(
        """UPDATE gpts SET
            name         = COALESCE($1, name),
            description  = COALESCE($2, description),
            instructions = COALESCE($3, instructions),
            model        = COALESCE($4, model),
            color        = COALESCE($5, color),
            is_shared    = COALESCE($6, is_shared),
            updated_at   = now()
           WHERE id=$7 RETURNING *""",
        body.name.strip() if body.name else None,
        body.description,
        body.instructions.strip() if body.instructions else None,
        body.model, body.color, body.is_shared, gid,
    )
    return _row(row)


@router.delete("/{gpt_id}")
async def delete_gpt(gpt_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    result = await pool.execute(
        "DELETE FROM gpts WHERE id=$1 AND creator_email=$2",
        uuid.UUID(gpt_id), user.email,
    )
    if result == "DELETE 0":
        raise HTTPException(404, "GPT niet gevonden of geen toegang")
    return {"deleted": gpt_id}


async def get_gpt_instructions(gpt_id: str) -> tuple[str, str] | None:
    """Returns (instructions, model) for a GPT, or None if not found."""
    pool = get_pool()
    row = await pool.fetchrow("SELECT instructions, model FROM gpts WHERE id=$1", uuid.UUID(gpt_id))
    if not row:
        return None
    return row["instructions"], row["model"]

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from routers.documents import _extract_text, _validate_document_file
from services.db import get_pool

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectOut(BaseModel):
    id: str
    name: str
    color: str
    context_prompt: str | None
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str
    color: str = "#2563eb"


class ProjectUpdate(BaseModel):
    name: str | None = None
    color: str | None = None
    context_prompt: str | None = None


class ProjectFileOut(BaseModel):
    id: str
    filename: str
    created_at: datetime


def _row_to_project(r) -> ProjectOut:
    return ProjectOut(
        id=str(r["id"]),
        name=r["name"],
        color=r["color"],
        context_prompt=r["context_prompt"],
        created_at=r["created_at"],
    )


@router.get("", response_model=list[ProjectOut])
async def list_projects(user: User = Depends(get_current_user)) -> list[ProjectOut]:
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT id, name, color, context_prompt, created_at
        FROM projects
        WHERE tenant_id=$1 AND user_email=$2
        ORDER BY created_at ASC
        """,
        user.tenant_id, user.email,
    )
    return [_row_to_project(r) for r in rows]


@router.post("", response_model=ProjectOut)
async def create_project(body: ProjectCreate, user: User = Depends(get_current_user)) -> ProjectOut:
    pool = get_pool()
    row = await pool.fetchrow(
        """
        INSERT INTO projects (tenant_id, user_email, name, color)
        VALUES ($1, $2, $3, $4)
        RETURNING id, name, color, context_prompt, created_at
        """,
        user.tenant_id, user.email, body.name.strip(), body.color,
    )
    return _row_to_project(row)


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: str,
    body: ProjectUpdate,
    user: User = Depends(get_current_user),
) -> ProjectOut:
    pool = get_pool()
    pid = uuid.UUID(project_id)
    existing = await pool.fetchrow(
        """
        SELECT id, name, color, context_prompt, created_at
        FROM projects
        WHERE id=$1 AND tenant_id=$2 AND user_email=$3
        """,
        pid, user.tenant_id, user.email,
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Project niet gevonden")

    new_name = body.name.strip() if body.name is not None else existing["name"]
    new_color = body.color if body.color is not None else existing["color"]
    new_prompt = body.context_prompt if body.context_prompt is not None else existing["context_prompt"]

    row = await pool.fetchrow(
        """
        UPDATE projects
        SET name=$1, color=$2, context_prompt=$3
        WHERE id=$4 AND tenant_id=$5 AND user_email=$6
        RETURNING id, name, color, context_prompt, created_at
        """,
        new_name, new_color, new_prompt, pid, user.tenant_id, user.email,
    )
    return _row_to_project(row)


@router.delete("/{project_id}")
async def delete_project(project_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    result = await pool.execute(
        "DELETE FROM projects WHERE id=$1 AND tenant_id=$2 AND user_email=$3",
        uuid.UUID(project_id), user.tenant_id, user.email,
    )
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Project niet gevonden")
    return {"deleted": project_id}


# --- Project files ---

@router.get("/{project_id}/files", response_model=list[ProjectFileOut])
async def list_project_files(
    project_id: str,
    user: User = Depends(get_current_user),
) -> list[ProjectFileOut]:
    pool = get_pool()
    pid = uuid.UUID(project_id)
    await _assert_project_owner(pool, pid, user.email, user.tenant_id)
    rows = await pool.fetch(
        "SELECT id, filename, created_at FROM project_files WHERE project_id=$1 ORDER BY created_at ASC",
        pid,
    )
    return [ProjectFileOut(id=str(r["id"]), filename=r["filename"], created_at=r["created_at"]) for r in rows]


@router.post("/{project_id}/files", response_model=ProjectFileOut)
async def upload_project_file(
    project_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
) -> ProjectFileOut:
    pool = get_pool()
    pid = uuid.UUID(project_id)
    await _assert_project_owner(pool, pid, user.email, user.tenant_id)

    name = file.filename or "bestand"
    raw = await file.read()
    _validate_document_file(name, raw)

    content = _extract_text(raw, name)
    if not content.strip():
        raise HTTPException(status_code=422, detail="Bestand heeft geen leesbare tekst")

    row = await pool.fetchrow(
        "INSERT INTO project_files (project_id, filename, content) VALUES ($1, $2, $3) RETURNING id, filename, created_at",
        pid, name, content,
    )
    return ProjectFileOut(id=str(row["id"]), filename=row["filename"], created_at=row["created_at"])


@router.delete("/{project_id}/files/{file_id}")
async def delete_project_file(
    project_id: str,
    file_id: str,
    user: User = Depends(get_current_user),
) -> dict:
    pool = get_pool()
    pid = uuid.UUID(project_id)
    await _assert_project_owner(pool, pid, user.email, user.tenant_id)
    result = await pool.execute(
        "DELETE FROM project_files WHERE id=$1 AND project_id=$2",
        uuid.UUID(file_id), pid,
    )
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Bestand niet gevonden")
    return {"deleted": file_id}


async def _assert_project_owner(pool, project_id: uuid.UUID, email: str, tenant_id: str) -> None:
    row = await pool.fetchrow(
        "SELECT id FROM projects WHERE id=$1 AND tenant_id=$2 AND user_email=$3",
        project_id, tenant_id, email,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Project niet gevonden")

import base64
import io
import json
import re
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from litellm import acompletion
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from services.db import get_pool

router = APIRouter(prefix="/gpts", tags=["gpts"])


class ReportPlaceholder(BaseModel):
    key: str
    label: str


class GptOut(BaseModel):
    id: str
    creator_email: str
    name: str
    description: str | None
    instructions: str
    model: str
    color: str
    is_shared: bool
    is_agent: bool
    report_placeholders: list[ReportPlaceholder]
    report_template: str | None
    report_template_name: str | None
    created_at: datetime


class GptCreate(BaseModel):
    name: str
    description: str | None = None
    instructions: str
    model: str = "gpt-4o"
    color: str = "#2563eb"
    is_shared: bool = True
    is_agent: bool = False
    report_placeholders: list[ReportPlaceholder] = []
    report_template: str | None = None
    report_template_name: str | None = None


class GptUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    instructions: str | None = None
    model: str | None = None
    color: str | None = None
    is_shared: bool | None = None
    is_agent: bool | None = None
    report_placeholders: list[ReportPlaceholder] | None = None
    report_template: str | None = None
    report_template_name: str | None = None


class ExportReportRequest(BaseModel):
    messages: list[dict]
    model: str = "gpt-4o"


def _parse_json(value) -> list | dict:
    if isinstance(value, str):
        return json.loads(value)
    return value or []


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
        is_agent=r["is_agent"],
        report_placeholders=[ReportPlaceholder(**p) for p in _parse_json(r["report_placeholders"])],
        report_template=r["report_template"],
        report_template_name=r["report_template_name"],
        created_at=r["created_at"],
    )


def _fill_docx_template(template_bytes: bytes, values: dict[str, str]) -> bytes:
    from docx import Document

    doc = Document(io.BytesIO(template_bytes))

    def replace_in_para(para) -> None:
        if not any(f"{{{{{k}}}}}" in para.text for k in values):
            return
        full_text = para.text
        for k, v in values.items():
            full_text = full_text.replace(f"{{{{{k}}}}}", str(v))
        for run in para.runs:
            run.text = ""
        if para.runs:
            para.runs[0].text = full_text
        else:
            para.add_run(full_text)

    for para in doc.paragraphs:
        replace_in_para(para)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    replace_in_para(para)

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


@router.get("", response_model=list[GptOut])
async def list_gpts(user: User = Depends(get_current_user)) -> list[GptOut]:
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT * FROM gpts
        WHERE tenant_id=$1 AND (is_shared=true OR creator_email=$2)
        ORDER BY created_at ASC
        """,
        user.tenant_id, user.email,
    )
    return [_row(r) for r in rows]


@router.post("", response_model=GptOut)
async def create_gpt(body: GptCreate, user: User = Depends(get_current_user)) -> GptOut:
    pool = get_pool()
    row = await pool.fetchrow(
        """INSERT INTO gpts
           (tenant_id, creator_email, name, description, instructions, model, color, is_shared, is_agent,
            report_placeholders, report_template, report_template_name)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING *""",
        user.tenant_id, user.email, body.name.strip(), body.description, body.instructions.strip(),
        body.model, body.color, body.is_shared, body.is_agent,
        json.dumps([p.model_dump() for p in body.report_placeholders]),
        body.report_template,
        body.report_template_name,
    )
    return _row(row)


@router.patch("/{gpt_id}", response_model=GptOut)
async def update_gpt(gpt_id: str, body: GptUpdate, user: User = Depends(get_current_user)) -> GptOut:
    pool = get_pool()
    gid = uuid.UUID(gpt_id)
    existing = await pool.fetchrow(
        "SELECT * FROM gpts WHERE id=$1 AND tenant_id=$2 AND creator_email=$3",
        gid, user.tenant_id, user.email,
    )
    if not existing:
        raise HTTPException(404, "GPT niet gevonden of geen toegang")

    placeholders_json = (
        json.dumps([p.model_dump() for p in body.report_placeholders])
        if body.report_placeholders is not None
        else None
    )

    row = await pool.fetchrow(
        """UPDATE gpts SET
            name                 = COALESCE($1, name),
            description          = COALESCE($2, description),
            instructions         = COALESCE($3, instructions),
            model                = COALESCE($4, model),
            color                = COALESCE($5, color),
            is_shared            = COALESCE($6, is_shared),
            is_agent             = COALESCE($7, is_agent),
            report_placeholders  = COALESCE($8::jsonb, report_placeholders),
            report_template      = $9,
            report_template_name = $10,
            updated_at           = now()
           WHERE id=$11 AND tenant_id=$12 AND creator_email=$13 RETURNING *""",
        body.name.strip() if body.name else None,
        body.description,
        body.instructions.strip() if body.instructions else None,
        body.model, body.color, body.is_shared, body.is_agent,
        placeholders_json,
        body.report_template,
        body.report_template_name,
        gid,
        user.tenant_id,
        user.email,
    )
    return _row(row)


@router.delete("/{gpt_id}")
async def delete_gpt(gpt_id: str, user: User = Depends(get_current_user)) -> dict:
    pool = get_pool()
    result = await pool.execute(
        "DELETE FROM gpts WHERE id=$1 AND tenant_id=$2 AND creator_email=$3",
        uuid.UUID(gpt_id), user.tenant_id, user.email,
    )
    if result == "DELETE 0":
        raise HTTPException(404, "GPT niet gevonden of geen toegang")
    return {"deleted": gpt_id}


@router.post("/{gpt_id}/export-report")
async def export_report(
    gpt_id: str,
    body: ExportReportRequest,
    user: User = Depends(get_current_user),
) -> dict:
    pool = get_pool()
    row = await pool.fetchrow(
        """
        SELECT * FROM gpts
        WHERE id=$1 AND tenant_id=$2 AND (is_shared=true OR creator_email=$3)
        """,
        uuid.UUID(gpt_id), user.tenant_id, user.email,
    )
    if not row:
        raise HTTPException(404, "GPT niet gevonden")

    placeholders = _parse_json(row["report_placeholders"])
    template_b64: str | None = row["report_template"]
    template_name: str = row["report_template_name"] or "rapport.docx"

    if not placeholders or not template_b64:
        raise HTTPException(400, "Deze GPT heeft geen rapporttemplate geconfigureerd")

    conv_lines = "\n".join(
        f"[{'Gebruiker' if m.get('role') == 'user' else 'Assistent'}]: {m.get('content', '')}"
        for m in body.messages[-30:]
        if m.get("role") in ("user", "assistant") and m.get("content")
    )
    schema_desc = "\n".join(f"- {p['key']}: {p['label']}" for p in placeholders)
    keys_example = "{" + ", ".join(f'"{p["key"]}": "..."' for p in placeholders) + "}"

    try:
        extraction = await acompletion(
            model=body.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Je krijgt een gesprek en een lijst velden die ingevuld moeten worden voor een rapporttemplate. "
                        "Extraheer voor elk veld de meest relevante inhoud uit het gesprek. "
                        f"Retourneer UITSLUITEND geldige JSON zonder andere tekst: {keys_example}"
                    ),
                },
                {
                    "role": "user",
                    "content": f"Velden:\n{schema_desc}\n\nGesprek:\n{conv_lines}",
                },
            ],
            max_tokens=2000,
            temperature=0,
        )
        raw = extraction.choices[0].message.content.strip()
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        values: dict = json.loads(raw)
    except Exception as e:
        raise HTTPException(500, f"Extractie van rapportvelden mislukt: {e}")

    try:
        template_bytes = base64.b64decode(template_b64)
        filled_bytes = _fill_docx_template(template_bytes, values)
        result_b64 = base64.b64encode(filled_bytes).decode()
    except Exception as e:
        raise HTTPException(500, f"Template invullen mislukt: {e}")

    stem = template_name.rsplit(".", 1)[0]
    return {"docx_base64": result_b64, "filename": f"{stem}_ingevuld.docx"}


async def get_gpt_data(gpt_id: str, tenant_id: str, user_email: str) -> tuple[str, str, bool] | None:
    """Returns (instructions, model, is_agent) for a GPT, or None if not found."""
    pool = get_pool()
    row = await pool.fetchrow(
        """
        SELECT instructions, model, is_agent
        FROM gpts
        WHERE id=$1 AND tenant_id=$2 AND (is_shared=true OR creator_email=$3)
        """,
        uuid.UUID(gpt_id), tenant_id, user_email,
    )
    if not row:
        return None
    return row["instructions"], row["model"], row["is_agent"]

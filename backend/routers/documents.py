import io

from fastapi import APIRouter, Depends, HTTPException, UploadFile, Form

from auth import get_current_user
from models.documents import IngestRequest, IngestResponse, SearchRequest, SearchResponse, UploadResponse
from models.user import User
from services import graph, rag

router = APIRouter(prefix="/documents", tags=["documents"])

SUPPORTED_TYPES = {
    "text/plain": "txt",
    "text/markdown": "md",
    "application/pdf": "pdf",
}


def _chunk_text(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    chunks = []
    start = 0
    while start < len(text):
        end = start + size
        chunks.append(text[start:end].strip())
        start += size - overlap
    return [c for c in chunks if c]


def _extract_text(content: bytes, filename: str) -> str:
    if filename.endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content))
            return "\n\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"PDF kon niet worden gelezen: {exc}")
    if filename.endswith(".xlsx"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
            parts = []
            for sheet in wb.worksheets:
                rows = list(sheet.iter_rows(values_only=True))
                if not rows:
                    continue
                parts.append(f"## {sheet.title}")
                for row in rows:
                    parts.append("\t".join("" if v is None else str(v) for v in row))
            return "\n".join(parts)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Excel kon niet worden gelezen: {exc}")
    if filename.endswith(".csv"):
        import csv
        text = content.decode("utf-8", errors="ignore")
        reader = csv.reader(text.splitlines())
        return "\n".join("\t".join(row) for row in reader)
    return content.decode("utf-8", errors="ignore")


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile,
    collection: str = Form(default="BindKennisbank"),
    user: User = Depends(get_current_user),
) -> UploadResponse:
    name = file.filename or "onbekend"
    if not name.endswith((".txt", ".md", ".pdf", ".xlsx", ".csv")):
        raise HTTPException(status_code=415, detail="Gebruik txt, md, pdf, xlsx of csv.")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Bestand te groot (max 10 MB).")

    text = _extract_text(content, name)
    raw_chunks = _chunk_text(text)

    if not raw_chunks:
        raise HTTPException(status_code=422, detail="Geen tekst gevonden in het bestand.")

    chunks = [{"content": c, "source": name, "title": name} for c in raw_chunks]
    indexed = await rag.ingest_chunks(chunks, collection=collection)

    return UploadResponse(chunks_indexed=indexed, source=name, collection=collection)


@router.post("/extract")
async def extract_document(
    file: UploadFile,
    user: User = Depends(get_current_user),
) -> dict:
    name = file.filename or "document"
    if not name.endswith((".txt", ".md", ".pdf", ".xlsx", ".csv")):
        raise HTTPException(status_code=415, detail="Gebruik txt, md, pdf, xlsx of csv.")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Bestand te groot (max 10 MB).")
    text = _extract_text(content, name)
    return {"filename": name, "text": text[:30000]}


@router.post("/search", response_model=SearchResponse)
async def search_documents(
    body: SearchRequest,
    user: User = Depends(get_current_user),
) -> SearchResponse:
    chunks = await rag.search(query=body.query, collection=body.collection, limit=body.limit)
    return SearchResponse(results=chunks)


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(
    body: IngestRequest,
    user: User = Depends(get_current_user),
) -> IngestResponse:
    name, raw = await graph.get_file_content(file_id=body.file_id, user_email=user.email)

    if not name.endswith((".txt", ".md", ".pdf")):
        raise HTTPException(status_code=415, detail=f"Bestandstype niet ondersteund: {name}")

    text = _extract_text(raw, name)
    chunks = [{"content": c, "source": name, "title": name} for c in _chunk_text(text)]
    indexed = await rag.ingest_chunks(chunks, collection=body.collection)

    return IngestResponse(chunks_indexed=indexed, source=name)


@router.get("/files")
async def list_files(
    folder: str = "root",
    user: User = Depends(get_current_user),
) -> list[dict]:
    return await graph.list_drive_files(user_email=user.email, folder_path=folder)

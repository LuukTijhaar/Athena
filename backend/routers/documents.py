import io

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from auth import get_current_user
from models.user import User

router = APIRouter(prefix="/documents", tags=["documents"])

SUPPORTED_TYPES = {
    "text/plain": "txt",
    "text/markdown": "md",
    "application/pdf": "pdf",
}
SUPPORTED_EXTENSIONS = (".txt", ".md", ".pdf", ".xlsx", ".csv")
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024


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


def _validate_document_file(name: str, content: bytes) -> None:
    if not name.lower().endswith(SUPPORTED_EXTENSIONS):
        raise HTTPException(status_code=415, detail="Gebruik txt, md, pdf, xlsx of csv.")
    if len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Bestand te groot (max 10 MB).")


@router.post("/extract")
async def extract_document(
    file: UploadFile,
    _: User = Depends(get_current_user),
) -> dict:
    name = file.filename or "document"
    content = await file.read()
    _validate_document_file(name, content)
    text = _extract_text(content, name)
    return {"filename": name, "text": text[:30000]}

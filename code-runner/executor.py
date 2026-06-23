"""Minimale sandbox-executor: voert Python code uit in een tijdelijke map en
geeft stdout, stderr en gegenereerde bestanden terug als base64."""

import base64
import mimetypes
import os
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Athena code-runner")

MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB per bestand
MAX_TOTAL_SIZE = 50 * 1024 * 1024  # 50 MB totaal


class RunRequest(BaseModel):
    code: str
    timeout: int = 30


class FileResult(BaseModel):
    name: str
    data: str  # base64
    mime: str
    size: int


class RunResponse(BaseModel):
    stdout: str
    stderr: str
    files: list[FileResult]
    timed_out: bool = False


@app.post("/run", response_model=RunResponse)
def run_code(req: RunRequest) -> RunResponse:
    with tempfile.TemporaryDirectory() as tmpdir:
        script = Path(tmpdir) / "script.py"
        script.write_text(req.code, encoding="utf-8")

        timed_out = False
        try:
            result = subprocess.run(
                ["python", str(script)],
                capture_output=True,
                text=True,
                timeout=req.timeout,
                cwd=tmpdir,
                # Geen netwerktoegang nodig — container heeft al geen internet
            )
            stdout = result.stdout[:20_000]  # max 20k tekens stdout
            stderr = result.stderr[:5_000]
        except subprocess.TimeoutExpired:
            stdout = ""
            stderr = f"Timeout: code duurde langer dan {req.timeout} seconden."
            timed_out = True

        files: list[FileResult] = []
        total_size = 0
        for entry in sorted(Path(tmpdir).iterdir()):
            if entry.name == "script.py" or not entry.is_file():
                continue
            size = entry.stat().st_size
            if size > MAX_FILE_SIZE or total_size + size > MAX_TOTAL_SIZE:
                continue
            mime = mimetypes.guess_type(entry.name)[0] or "application/octet-stream"
            data = base64.b64encode(entry.read_bytes()).decode()
            files.append(FileResult(name=entry.name, data=data, mime=mime, size=size))
            total_size += size

        return RunResponse(stdout=stdout, stderr=stderr, files=files, timed_out=timed_out)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

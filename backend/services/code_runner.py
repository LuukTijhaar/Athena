"""Client voor de code-runner sandbox container."""

import httpx

from config import settings
from logger import logger

CODE_RUNNER_URL = getattr(settings, "code_runner_url", "http://localhost:8081")


async def run_python(code: str, timeout: int = 30) -> dict:
    """Stuurt Python code naar de sandbox en geeft stdout, stderr en bestanden terug."""
    try:
        async with httpx.AsyncClient(timeout=timeout + 5) as client:
            resp = await client.post(
                f"{CODE_RUNNER_URL}/run",
                json={"code": code, "timeout": timeout},
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.ConnectError:
        logger.error("code_runner_unavailable", url=CODE_RUNNER_URL)
        return {
            "stdout": "",
            "stderr": "Code-runner is niet beschikbaar. Start de Docker container met: docker compose up code-runner",
            "files": [],
            "timed_out": False,
        }
    except Exception as e:
        logger.error("code_runner_error", error=str(e))
        return {"stdout": "", "stderr": f"Uitvoerfout: {e}", "files": [], "timed_out": False}

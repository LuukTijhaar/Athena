import httpx
import msal

from config import settings
from logger import logger

_GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def _get_app_token() -> str:
    app = msal.ConfidentialClientApplication(
        client_id=settings.azure_client_id,
        client_credential=settings.azure_client_secret,
        authority=f"https://login.microsoftonline.com/{settings.azure_tenant_id}",
    )
    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" not in result:
        raise RuntimeError(f"Could not acquire Graph token: {result.get('error_description')}")
    return result["access_token"]


async def get_file_content(file_id: str, user_email: str) -> tuple[str, bytes]:
    """Return (filename, raw_bytes) for a OneDrive file."""
    token = _get_app_token()
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient() as client:
        meta = await client.get(
            f"{_GRAPH_BASE}/users/{user_email}/drive/items/{file_id}",
            headers=headers,
        )
        meta.raise_for_status()
        name: str = meta.json()["name"]

        content_resp = await client.get(
            f"{_GRAPH_BASE}/users/{user_email}/drive/items/{file_id}/content",
            headers=headers,
            follow_redirects=True,
        )
        content_resp.raise_for_status()

    logger.info("graph_file_download", file_id=file_id, name=name, size=len(content_resp.content))
    return name, content_resp.content


async def list_drive_files(user_email: str, folder_path: str = "root") -> list[dict]:
    token = _get_app_token()
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{_GRAPH_BASE}/users/{user_email}/drive/{folder_path}/children",
            headers=headers,
            params={"$select": "id,name,size,lastModifiedDateTime,file"},
        )
        resp.raise_for_status()

    items = resp.json().get("value", [])
    logger.info("graph_list_files", user_email=user_email, count=len(items))
    return items

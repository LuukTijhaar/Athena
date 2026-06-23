import base64
import json

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import settings
from logger import logger
from models.user import User
from services.tenants import ensure_tenant, normalize_tenant_id

_bearer = HTTPBearer()


def _decode_jwt_claims(token: str) -> dict:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload.encode("utf-8")))
    except Exception:
        return {}


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> User:
    token = credentials.credentials
    claims = _decode_jwt_claims(token)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://graph.microsoft.com/v1.0/me",
                headers={"Authorization": f"Bearer {token}"},
                timeout=5,
            )

        if resp.status_code != 200:
            logger.warning("auth_failed", reason="graph_rejected", status=resp.status_code)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        data = resp.json()
        email = (data.get("userPrincipalName") or data.get("mail") or claims.get("preferred_username") or "").lower()
        name = data.get("displayName", "")
        oid = data.get("id") or claims.get("oid", "")
        tenant_id = normalize_tenant_id(
            claims.get("tid") or settings.default_tenant_id or settings.azure_tenant_id
        )

        if not email:
            logger.warning("auth_failed", reason="missing_email_claim")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        await ensure_tenant(tenant_id)

        logger.info("auth_success", email=email, tenant_id=tenant_id)
        return User(email=email, name=name, oid=oid, tenant_id=tenant_id)

    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("auth_failed", reason=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validatie mislukt",
        ) from exc

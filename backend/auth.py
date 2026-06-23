import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from logger import logger
from models.user import User

_bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> User:
    token = credentials.credentials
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
        email = data.get("userPrincipalName") or data.get("mail", "")
        name = data.get("displayName", "")
        oid = data.get("id", "")

        logger.info("auth_success", email=email)
        return User(email=email, name=name, oid=oid)

    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("auth_failed", reason=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validatie mislukt",
        ) from exc

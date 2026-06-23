import re

from services.db import get_pool


def normalize_tenant_id(value: str | None) -> str:
    tenant_id = (value or "default").strip().lower()
    return tenant_id or "default"


def tenant_user_id(tenant_id: str, email: str) -> str:
    return f"{normalize_tenant_id(tenant_id)}:{email.strip().lower()}"


def tenant_safe_slug(tenant_id: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", normalize_tenant_id(tenant_id)).strip("_") or "default"


async def ensure_tenant(tenant_id: str, name: str | None = None) -> None:
    normalized = normalize_tenant_id(tenant_id)
    pool = get_pool()
    await pool.execute(
        """
        INSERT INTO tenants (id, name)
        VALUES ($1, $2)
        ON CONFLICT (id) DO UPDATE
            SET name = COALESCE(EXCLUDED.name, tenants.name)
        """,
        normalized,
        name or normalized,
    )

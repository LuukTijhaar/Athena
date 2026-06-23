from services.db import get_pool

DEFAULTS: dict[str, str] = {
    "default_model": "gpt-4o",
    "image_model": "gpt-image-1",
    "query_model": "gpt-4o-mini",
    "clarification_model": "gpt-4o-mini",
    "deep_search_results": "5",
    "rag_chunk_count": "5",
    "max_attachment_mb": "10",
}


async def get_all() -> dict[str, str]:
    pool = get_pool()
    rows = await pool.fetch("SELECT key, value FROM app_settings")
    result = dict(DEFAULTS)
    for row in rows:
        result[row["key"]] = row["value"]
    return result


async def get(key: str) -> str:
    pool = get_pool()
    row = await pool.fetchrow("SELECT value FROM app_settings WHERE key=$1", key)
    if row:
        return row["value"]
    return DEFAULTS.get(key, "")


async def set_many(updates: dict[str, str]) -> None:
    pool = get_pool()
    async with pool.acquire() as conn:
        for key, value in updates.items():
            await conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES ($1, $2, now())
                ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=now()
                """,
                key, value,
            )

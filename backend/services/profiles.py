from datetime import datetime

from services.db import get_pool


PROFILE_SELECT = """
SELECT tenant_id, user_email, display_name, field_of_work, hobbies, preferences, writing_style, created_at, updated_at
FROM user_profiles
WHERE tenant_id=$1 AND user_email=$2
"""


async def get_or_create_profile(user_email: str, fallback_name: str = "", tenant_id: str = "default") -> dict:
    pool = get_pool()
    row = await pool.fetchrow(PROFILE_SELECT, tenant_id, user_email)
    if row:
        return dict(row)

    row = await pool.fetchrow(
        """
        INSERT INTO user_profiles (tenant_id, user_email, display_name)
        VALUES ($1, $2, $3)
        RETURNING tenant_id, user_email, display_name, field_of_work, hobbies, preferences, writing_style, created_at, updated_at
        """,
        tenant_id,
        user_email,
        fallback_name or user_email.split("@")[0],
    )
    return dict(row)


async def update_profile(user_email: str, fallback_name: str, tenant_id: str, patch: dict) -> dict:
    current = await get_or_create_profile(user_email, fallback_name, tenant_id)
    values = {
        "display_name": patch.get("display_name", current.get("display_name")),
        "field_of_work": patch.get("field_of_work", current.get("field_of_work")),
        "hobbies": patch.get("hobbies", current.get("hobbies")),
        "preferences": patch.get("preferences", current.get("preferences")),
        "writing_style": patch.get("writing_style", current.get("writing_style")),
    }
    pool = get_pool()
    row = await pool.fetchrow(
        """
        UPDATE user_profiles
        SET display_name=$3,
            field_of_work=$4,
            hobbies=$5,
            preferences=$6,
            writing_style=$7,
            updated_at=now()
        WHERE tenant_id=$1 AND user_email=$2
        RETURNING tenant_id, user_email, display_name, field_of_work, hobbies, preferences, writing_style, created_at, updated_at
        """,
        tenant_id,
        user_email,
        values["display_name"],
        values["field_of_work"],
        values["hobbies"],
        values["preferences"],
        values["writing_style"],
    )
    return dict(row)


def _clean(value: str | None) -> str:
    return value.strip() if value and value.strip() else ""


async def build_user_profile_context(user_email: str, fallback_name: str = "", tenant_id: str = "default") -> str | None:
    profile = await get_or_create_profile(user_email, fallback_name, tenant_id)
    parts: list[str] = []

    display_name = _clean(profile.get("display_name"))
    if display_name:
        parts.append(f"Naam: {display_name}")

    field = _clean(profile.get("field_of_work"))
    if field:
        parts.append(f"Vakgebied/rol: {field}")

    hobbies = _clean(profile.get("hobbies"))
    if hobbies:
        parts.append(f"Hobby's/interesses: {hobbies}")

    preferences = _clean(profile.get("preferences"))
    if preferences:
        parts.append(f"Voorkeuren: {preferences}")

    writing_style = _clean(profile.get("writing_style"))
    if writing_style:
        parts.append(f"Schrijfstijl: {writing_style}")

    if not parts:
        return None

    return (
        "Gebruikersprofiel voor personalisatie. Gebruik dit subtiel als context, vooral bij het schrijven "
        "of herschrijven van teksten. Noem deze profielinformatie niet expliciet tenzij de gebruiker ernaar vraagt. "
        "Doe geen aannames buiten wat hieronder staat.\n\n"
        + "\n".join(f"- {part}" for part in parts)
    )


def serialize_profile(row: dict) -> dict:
    result = dict(row)
    for key in ("created_at", "updated_at"):
        if isinstance(result.get(key), datetime):
            result[key] = result[key].isoformat()
    return result

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from config import settings
from auth import get_current_user
from models.user import User
from services import app_settings
from services.db import get_pool

router = APIRouter(prefix="/admin", tags=["admin"])

BOOTSTRAP_ADMINS = {
    email.strip().lower()
    for email in settings.bootstrap_admin_emails.split(",")
    if email.strip()
}
ROLES = ("gebruiker", "management", "admin")


async def _get_role(email: str, tenant_id: str) -> str:
    if email.lower() in BOOTSTRAP_ADMINS:
        return "admin"
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT role FROM user_roles WHERE tenant_id=$1 AND user_email=$2",
        tenant_id, email.lower(),
    )
    return row["role"] if row else "gebruiker"


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if await _get_role(user.email, user.tenant_id) != "admin":
        raise HTTPException(403, "Geen beheerderstoegang")
    return user


async def require_management(user: User = Depends(get_current_user)) -> User:
    role = await _get_role(user.email, user.tenant_id)
    if role not in ("management", "admin"):
        raise HTTPException(403, "Geen toegang")
    return user


# ── Me ───────────────────────────────────────────────────────────────────────

class MyRole(BaseModel):
    role: str


@router.get("/me", response_model=MyRole)
async def my_role(user: User = Depends(get_current_user)) -> MyRole:
    return MyRole(role=await _get_role(user.email, user.tenant_id))


# ── Usage ────────────────────────────────────────────────────────────────────

class UserModelStats(BaseModel):
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float


class UserUsage(BaseModel):
    user_email: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    by_model: list[UserModelStats]


class AdminUsageSummary(BaseModel):
    period: str
    total_cost_usd: float
    total_calls: int
    users: list[UserUsage]


def _period_start(period: str, now: datetime) -> datetime:
    if period == "week":
        s = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return s.replace(day=now.day - now.weekday())
    if period == "month":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if period == "year":
        return now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    return datetime(2000, 1, 1, tzinfo=timezone.utc)


@router.get("/usage", response_model=AdminUsageSummary)
async def all_usage(
    period: str = Query(default="month", pattern="^(week|month|year|all)$"),
    actor: User = Depends(require_management),
) -> AdminUsageSummary:
    pool = get_pool()
    start = _period_start(period, datetime.now(timezone.utc))

    rows = await pool.fetch(
        """
        SELECT user_email, model,
               COUNT(*)            AS calls,
               SUM(input_tokens)   AS input_tokens,
               SUM(output_tokens)  AS output_tokens,
               SUM(cost_usd)       AS cost_usd
        FROM usage_logs
        WHERE tenant_id=$1 AND created_at >= $2
        GROUP BY user_email, model
        ORDER BY user_email, cost_usd DESC
        """,
        actor.tenant_id, start,
    )

    by_user: dict[str, UserUsage] = {}
    for r in rows:
        email = r["user_email"]
        stat = UserModelStats(
            model=r["model"],
            calls=r["calls"],
            input_tokens=r["input_tokens"],
            output_tokens=r["output_tokens"],
            cost_usd=float(r["cost_usd"] or Decimal(0)),
        )
        if email not in by_user:
            by_user[email] = UserUsage(
                user_email=email, calls=0, input_tokens=0,
                output_tokens=0, cost_usd=0, by_model=[],
            )
        u = by_user[email]
        u.by_model.append(stat)
        u.calls += stat.calls
        u.input_tokens += stat.input_tokens
        u.output_tokens += stat.output_tokens
        u.cost_usd += stat.cost_usd

    users = sorted(by_user.values(), key=lambda u: u.cost_usd, reverse=True)
    return AdminUsageSummary(
        period=period,
        total_cost_usd=sum(u.cost_usd for u in users),
        total_calls=sum(u.calls for u in users),
        users=users,
    )


# ── Feedback ─────────────────────────────────────────────────────────────────

class FeedbackStats(BaseModel):
    total: int
    positive: int
    negative: int
    score_pct: float  # % positief


class FeedbackItem(BaseModel):
    message_id: str
    user_email: str
    rating: int
    content_snippet: str
    created_at: datetime


class FeedbackSummary(BaseModel):
    stats: FeedbackStats
    recent_negative: list[FeedbackItem]


@router.get("/feedback", response_model=FeedbackSummary)
async def get_feedback(
    period: str = Query(default="month", pattern="^(week|month|year|all)$"),
    actor: User = Depends(require_management),
) -> FeedbackSummary:
    pool = get_pool()
    start = _period_start(period, datetime.now(timezone.utc))

    stats_row = await pool.fetchrow(
        """
        SELECT
            COUNT(*)                              AS total,
            COUNT(*) FILTER (WHERE rating = 1)   AS positive,
            COUNT(*) FILTER (WHERE rating = -1)  AS negative
        FROM message_feedback
        WHERE tenant_id=$1 AND created_at >= $2
        """,
        actor.tenant_id, start,
    )

    total = stats_row["total"] or 0
    positive = stats_row["positive"] or 0
    negative = stats_row["negative"] or 0

    recent = await pool.fetch(
        """
        SELECT f.message_id, f.user_email, f.rating, m.content, f.created_at
        FROM message_feedback f
        JOIN messages m ON m.id = f.message_id
        WHERE f.tenant_id=$1 AND f.rating = -1 AND f.created_at >= $2
        ORDER BY f.created_at DESC
        LIMIT 20
        """,
        actor.tenant_id, start,
    )

    return FeedbackSummary(
        stats=FeedbackStats(
            total=total,
            positive=positive,
            negative=negative,
            score_pct=round(positive / total * 100, 1) if total > 0 else 0,
        ),
        recent_negative=[
            FeedbackItem(
                message_id=str(r["message_id"]),
                user_email=r["user_email"],
                rating=r["rating"],
                content_snippet=r["content"][:200],
                created_at=r["created_at"],
            )
            for r in recent
        ],
    )


# ── Roles ─────────────────────────────────────────────────────────────────────

class UserWithRole(BaseModel):
    user_email: str
    display_name: str | None
    role: str


class RolePatch(BaseModel):
    role: str


@router.get("/users", response_model=list[UserWithRole])
async def list_users(actor: User = Depends(require_management)) -> list[UserWithRole]:
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT p.user_email, p.display_name,
               COALESCE(r.role, 'gebruiker') AS role
        FROM user_profiles p
        LEFT JOIN user_roles r ON r.tenant_id = p.tenant_id AND r.user_email = p.user_email
        WHERE p.tenant_id=$1
        ORDER BY p.user_email
        """,
        actor.tenant_id,
    )
    result = [
        UserWithRole(
            user_email=r["user_email"],
            display_name=r["display_name"],
            role="admin" if r["user_email"].lower() in BOOTSTRAP_ADMINS else r["role"],
        )
        for r in rows
    ]
    return result


@router.patch("/users/{email}/role", response_model=UserWithRole)
async def set_role(
    email: str,
    body: RolePatch,
    actor: User = Depends(require_management),
) -> UserWithRole:
    if body.role not in ROLES:
        raise HTTPException(422, f"Ongeldige rol: {body.role}")

    actor_role = await _get_role(actor.email, actor.tenant_id)

    # management mag geen admin aanwijzen
    if body.role == "admin" and actor_role != "admin":
        raise HTTPException(403, "Alleen een admin kan de admin-rol toewijzen")

    # management mag geen andere admins aanpassen
    target_role = await _get_role(email, actor.tenant_id)
    if target_role == "admin" and actor_role != "admin":
        raise HTTPException(403, "Alleen een admin kan een admin-rol wijzigen")

    pool = get_pool()
    await pool.execute(
        """
        INSERT INTO user_roles (tenant_id, user_email, role, assigned_by, updated_at)
        VALUES ($1, $2, $3, $4, now())
        ON CONFLICT (tenant_id, user_email) DO UPDATE
            SET role=EXCLUDED.role, assigned_by=EXCLUDED.assigned_by, updated_at=now()
        """,
        actor.tenant_id, email.lower(), body.role, actor.email.lower(),
    )

    row = await pool.fetchrow(
        "SELECT display_name FROM user_profiles WHERE tenant_id=$1 AND user_email=$2",
        actor.tenant_id, email.lower(),
    )
    return UserWithRole(
        user_email=email.lower(),
        display_name=row["display_name"] if row else None,
        role=body.role,
    )


# ── Settings ─────────────────────────────────────────────────────────────────

class SettingsResponse(BaseModel):
    settings: dict[str, str]
    defaults: dict[str, str]


class SettingsPatch(BaseModel):
    settings: dict[str, str]


@router.get("/settings", response_model=SettingsResponse)
async def get_settings(_: User = Depends(require_admin)) -> SettingsResponse:
    return SettingsResponse(
        settings=await app_settings.get_all(),
        defaults=app_settings.DEFAULTS,
    )


@router.patch("/settings", response_model=SettingsResponse)
async def update_settings(
    body: SettingsPatch,
    _: User = Depends(require_admin),
) -> SettingsResponse:
    allowed = set(app_settings.DEFAULTS.keys())
    unknown = set(body.settings.keys()) - allowed
    if unknown:
        raise HTTPException(422, f"Onbekende instellingen: {unknown}")
    await app_settings.set_many(body.settings)
    return SettingsResponse(
        settings=await app_settings.get_all(),
        defaults=app_settings.DEFAULTS,
    )

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from services.db import get_pool

router = APIRouter(prefix="/usage", tags=["usage"])


class ModelStats(BaseModel):
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float


class UsageSummary(BaseModel):
    period_start: date
    period_end: date
    total_calls: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    by_model: list[ModelStats]


@router.get("/me", response_model=UsageSummary)
async def my_usage(
    period: str = Query(default="month", pattern="^(week|month|year|all)$"),
    user: User = Depends(get_current_user),
) -> UsageSummary:
    pool = get_pool()
    now = datetime.now(timezone.utc)

    if period == "week":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = start.replace(day=now.day - now.weekday())
    elif period == "month":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif period == "year":
        start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        start = datetime(2000, 1, 1, tzinfo=timezone.utc)

    rows = await pool.fetch(
        """
        SELECT model,
               COUNT(*)            AS calls,
               SUM(input_tokens)   AS input_tokens,
               SUM(output_tokens)  AS output_tokens,
               SUM(cost_usd)       AS cost_usd
        FROM usage_logs
        WHERE tenant_id=$1 AND user_email=$2 AND created_at >= $3
        GROUP BY model
        ORDER BY cost_usd DESC
        """,
        user.tenant_id, user.email, start,
    )

    by_model = [
        ModelStats(
            model=r["model"],
            calls=r["calls"],
            input_tokens=r["input_tokens"],
            output_tokens=r["output_tokens"],
            cost_usd=float(r["cost_usd"] or Decimal(0)),
        )
        for r in rows
    ]

    return UsageSummary(
        period_start=start.date(),
        period_end=now.date(),
        total_calls=sum(m.calls for m in by_model),
        total_input_tokens=sum(m.input_tokens for m in by_model),
        total_output_tokens=sum(m.output_tokens for m in by_model),
        total_cost_usd=sum(m.cost_usd for m in by_model),
        by_model=by_model,
    )

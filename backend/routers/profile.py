from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from auth import get_current_user
from models.user import User
from services.profiles import get_or_create_profile, serialize_profile, update_profile

router = APIRouter(prefix="/profile", tags=["profile"])


class UserProfileOut(BaseModel):
    tenant_id: str
    user_email: str
    display_name: str | None = None
    field_of_work: str | None = None
    hobbies: str | None = None
    preferences: str | None = None
    writing_style: str | None = None
    created_at: datetime
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    display_name: str | None = None
    field_of_work: str | None = None
    hobbies: str | None = None
    preferences: str | None = None
    writing_style: str | None = None


@router.get("/me", response_model=UserProfileOut)
async def get_my_profile(user: User = Depends(get_current_user)) -> dict:
    profile = await get_or_create_profile(user.email, user.name, user.tenant_id)
    return serialize_profile(profile)


@router.patch("/me", response_model=UserProfileOut)
async def update_my_profile(
    body: UserProfileUpdate,
    user: User = Depends(get_current_user),
) -> dict:
    profile = await update_profile(user.email, user.name, user.tenant_id, body.model_dump(exclude_unset=True))
    return serialize_profile(profile)

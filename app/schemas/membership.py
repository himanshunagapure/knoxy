from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# It restricts the API input to the three supported roles. For example, "owner" or "superuser" will fail request validation rather than entering the database.
MembershipRole = Literal["admin", "editor", "viewer"]


class MembershipCreate(BaseModel):
    email: EmailStr
    role: MembershipRole = "viewer"


class MembershipRoleUpdate(BaseModel):
    role: MembershipRole


class MembershipResponse(BaseModel):
    user_id: UUID
    email: EmailStr
    role: MembershipRole

    model_config = ConfigDict(from_attributes=True)
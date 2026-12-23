"""Authentication & RBAC Pydantic schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=255)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16, max_length=512)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, max_length=512)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserProfileResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
    permissions: list[str]
    created_at: datetime


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfileResponse


class AdminCreateUserRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=255)
    roles: list[str] = Field(default_factory=lambda: ["viewer"])


class UpdateUserRolesRequest(BaseModel):
    roles: list[str] = Field(..., min_length=1)


class UpdateUserStatusRequest(BaseModel):
    is_active: bool


class PermissionItem(BaseModel):
    id: UUID
    code: str
    description: str


class RoleItem(BaseModel):
    id: UUID
    name: str
    description: str
    permissions: list[str]


class AuditLogResponseItem(BaseModel):
    id: UUID
    user_id: Optional[UUID] = None
    action: str
    resource: str
    status: str
    details: dict[str, Any]
    created_at: datetime

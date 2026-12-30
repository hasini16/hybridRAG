"""Authentication request and response schemas."""

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """Register a new tenant account."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    default_role: str = Field(default="user", pattern="^(user|viewer|editor|admin)$")


class LoginRequest(BaseModel):
    """Authenticate an existing tenant account."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """Signed JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    tenant_id: UUID
    email: EmailStr
    roles: list[str]


class TenantContext(BaseModel):
    """Decoded authenticated tenant identity injected into routes."""

    tenant_id: UUID
    email: EmailStr
    roles: list[str]

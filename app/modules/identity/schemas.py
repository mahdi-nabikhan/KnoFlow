from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class RegisterRequest(BaseModel):
    tenant_name: str = Field(..., min_length=2, max_length=128)
    tenant_slug: str = Field(
        ..., min_length=2, max_length=128, pattern=r"^[a-z0-9]+(?:-[a-z0-0]+)*$"
    )
    email: EmailStr
    password: str = Field(..., max_length=128, min_length=8)
    confirm_password: str = Field(..., max_length=128, min_length=8)
    fullname: str = Field(default=None, max_length=256)

    @model_validator(mode="after")
    def password_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("password most be match")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str

    token_type: str = "bearer"


class TenantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    is_active: bool
    created_at: datetime


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    email: str
    fullname: str
    role: str
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserResponse
    tenant: TenantResponse
    tokens: TokenPair

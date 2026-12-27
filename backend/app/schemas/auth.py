from uuid import UUID

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(pattern="^(customer|restaurant|rider)$")
    name: str = Field(min_length=1, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    capacity: int = Field(default=1, ge=1, le=20)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class PhoneUpdateRequest(BaseModel):
    phone: str = Field(min_length=8, max_length=24)


class PhoneOTPRequest(BaseModel):
    otp: str = Field(pattern=r"^\d{4,8}$")


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Literal["customer", "restaurant", "rider", "admin"]
    user_id: UUID


class MeResponse(BaseModel):
    id: UUID
    email: EmailStr
    role: Literal["customer", "restaurant", "rider", "admin"]
    is_active: bool
    name: str | None = None
    phone: str | None = None
    phone_verified: bool | None = None

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(default="", max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    totp_code: str | None = Field(default=None, min_length=6, max_length=8)


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_verified: bool
    totp_enabled: bool
    data_mode: str
    trading_mode: str
    effective_trading_mode: str
    ai_consent: bool
    ai_provider: str | None
    preferences: dict
    google_linked: bool
    created_at: str | None


class TokenOut(BaseModel):
    user: UserOut
    csrf_token: str
    mfa_required: bool = False


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    password: str = Field(min_length=10, max_length=128)


class VerifyIn(BaseModel):
    token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)


class TotpVerifyIn(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class GoogleIn(BaseModel):
    code: str
    redirect_uri: str

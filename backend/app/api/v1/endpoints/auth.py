"""Authentication: register, login (+optional TOTP), refresh, logout, email
verification, password reset, Google OAuth, 2FA setup, session management."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from app.api.deps import ACCESS_COOKIE, CSRF_COOKIE, REFRESH_COOKIE, DB, CurrentUser, audit
from app.core.config import settings
from app.core.crypto import decrypt_text, encrypt_text
from app.core.email import send_email
from app.core.rate_limit import allow
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_csrf_token,
    random_token,
    sha256_hex,
    validate_password_strength,
    verify_password,
)
from app.models import EmailToken, User, UserSession
from app.schemas.auth import (
    ChangePasswordIn,
    ForgotIn,
    GoogleIn,
    LoginIn,
    RegisterIn,
    ResetIn,
    TokenOut,
    TotpVerifyIn,
    UserOut,
    VerifyIn,
)
from app.services.orders import effective_mode

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(u: User) -> UserOut:
    return UserOut(
        id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_verified=u.is_verified, totp_enabled=u.totp_enabled,
        data_mode=("demo" if settings.INVESTOS_MODE == "demo" else "connected") if settings.INVESTOS_MODE else (u.data_mode if settings.APP_MODE == "connected" else "demo"),
        trading_mode=u.trading_mode, effective_trading_mode=effective_mode(u),
        ai_consent=u.ai_consent, ai_provider=u.ai_provider, preferences=u.preferences or {}, google_linked=bool(u.google_sub),
        created_at=u.created_at.isoformat() if u.created_at else None,
    )


def _cookie_kwargs(max_age: int, http_only: bool = True) -> dict:
    return dict(max_age=max_age, httponly=http_only, secure=settings.COOKIE_SECURE, samesite="lax", domain=settings.COOKIE_DOMAIN or None, path="/")


def issue_session(db, request: Request, response: Response, user: User) -> TokenOut:
    sess = UserSession(
        user_id=user.id, refresh_token_hash="", user_agent=request.headers.get("user-agent", "")[:255],
        ip_address=(request.client.host if request.client else "")[:64], expires_at=datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(sess)
    db.flush()
    refresh = create_refresh_token(user.id, sess.id)
    sess.refresh_token_hash = sha256_hex(refresh)
    access = create_access_token(user.id, user.role, sess.id)
    csrf = new_csrf_token()
    user.last_login_at = datetime.now(UTC)
    db.commit()
    response.set_cookie(ACCESS_COOKIE, access, **_cookie_kwargs(settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60))
    response.set_cookie(REFRESH_COOKIE, refresh, **_cookie_kwargs(settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400))
    response.set_cookie(CSRF_COOKIE, csrf, **_cookie_kwargs(settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400, http_only=False))
    return TokenOut(user=user_out(user), csrf_token=csrf)


def _rate(request: Request, bucket: str) -> None:
    ip = request.client.host if request.client else "anon"
    ok, _ = allow(f"rl:auth:{bucket}:{ip}", settings.AUTH_RATE_LIMIT_PER_MINUTE, 60)
    if not ok:
        raise HTTPException(status_code=429, detail="Too many attempts. Please wait a minute.")


def _email_token(db, user: User, purpose: str, hours: int) -> str:
    raw = random_token(32)
    db.add(EmailToken(user_id=user.id, purpose=purpose, token_hash=sha256_hex(raw), expires_at=datetime.now(UTC) + timedelta(hours=hours)))
    db.flush()
    return raw


def _send_verification(db, user: User) -> None:
    raw = _email_token(db, user, "verify", 48)
    link = f"{settings.APP_URL}/verify-email?token={raw}"
    send_email(user.email, "Verify your InvestOS email", f"Hi {user.full_name or 'there'},\n\nConfirm your email by opening:\n{link}\n\nThe link expires in 48 hours.")


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, response: Response, db: DB):
    _rate(request, "register")
    if err := validate_password_strength(body.password):
        raise HTTPException(status_code=422, detail=err)
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(email=body.email.lower(), hashed_password=hash_password(body.password), full_name=body.full_name.strip(), data_mode="demo", trading_mode="read_only")
    db.add(user)
    db.flush()
    _send_verification(db, user)
    audit(db, request, user.id, "auth.register")
    return issue_session(db, request, response, user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, response: Response, db: DB):
    _rate(request, "login")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not user.hashed_password or not verify_password(body.password, user.hashed_password):
        audit(db, request, user.id if user else None, "auth.login_failed", meta={"email_known": bool(user)})
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")
    if user.totp_enabled:
        if not body.totp_code:
            return TokenOut(user=user_out(user), csrf_token="", mfa_required=True)
        import pyotp

        if not pyotp.TOTP(decrypt_text(user.totp_secret_enc)).verify(body.totp_code, valid_window=1):
            audit(db, request, user.id, "auth.mfa_failed")
            db.commit()
            raise HTTPException(status_code=401, detail="Invalid authentication code.")
    audit(db, request, user.id, "auth.login")
    return issue_session(db, request, response, user)


@router.post("/refresh", response_model=TokenOut)
def refresh(request: Request, response: Response, db: DB):
    raw = request.cookies.get(REFRESH_COOKIE)
    payload = decode_token(raw, "refresh") if raw else None
    if not payload:
        raise HTTPException(status_code=401, detail="Refresh token invalid")
    sess = db.get(UserSession, payload.get("sid", ""))
    if not sess or sess.revoked or sess.refresh_token_hash != sha256_hex(raw) or sess.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        raise HTTPException(status_code=401, detail="Session expired")
    user = db.get(User, sess.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account unavailable")
    # Rotate refresh token
    new_refresh = create_refresh_token(user.id, sess.id)
    sess.refresh_token_hash = sha256_hex(new_refresh)
    access = create_access_token(user.id, user.role, sess.id)
    csrf = request.cookies.get(CSRF_COOKIE) or new_csrf_token()
    db.commit()
    response.set_cookie(ACCESS_COOKIE, access, **_cookie_kwargs(settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60))
    response.set_cookie(REFRESH_COOKIE, new_refresh, **_cookie_kwargs(settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400))
    response.set_cookie(CSRF_COOKIE, csrf, **_cookie_kwargs(settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400, http_only=False))
    return TokenOut(user=user_out(user), csrf_token=csrf)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: DB):
    raw = request.cookies.get(REFRESH_COOKIE)
    payload = decode_token(raw, "refresh") if raw else None
    if payload:
        sess = db.get(UserSession, payload.get("sid", ""))
        if sess:
            sess.revoked = True
            audit(db, request, sess.user_id, "auth.logout")
            db.commit()
    for c in (ACCESS_COOKIE, REFRESH_COOKIE, CSRF_COOKIE):
        response.delete_cookie(c, path="/", domain=settings.COOKIE_DOMAIN or None)
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)


@router.post("/verify-email")
def verify_email(body: VerifyIn, request: Request, db: DB):
    tok = db.scalar(select(EmailToken).where(EmailToken.token_hash == sha256_hex(body.token), EmailToken.purpose == "verify", EmailToken.used == False))  # noqa: E712
    if not tok or tok.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        raise HTTPException(status_code=400, detail="Verification link is invalid or expired.")
    user = db.get(User, tok.user_id)
    user.is_verified = True
    tok.used = True
    audit(db, request, user.id, "auth.email_verified")
    db.commit()
    return {"ok": True}


@router.post("/resend-verification", status_code=202)
def resend_verification(user: CurrentUser, request: Request, db: DB):
    _rate(request, "resend")
    if user.is_verified:
        return {"ok": True, "already_verified": True}
    _send_verification(db, user)
    db.commit()
    return {"ok": True}


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotIn, request: Request, db: DB):
    _rate(request, "forgot")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user and user.hashed_password:
        raw = _email_token(db, user, "reset", 2)
        link = f"{settings.APP_URL}/reset-password?token={raw}"
        send_email(user.email, "Reset your InvestOS password", f"Open this link to choose a new password (valid 2 hours):\n{link}\n\nIf you did not request this, ignore this email.")
        audit(db, request, user.id, "auth.password_reset_requested")
        db.commit()
    return {"ok": True}  # Always 202 to avoid account enumeration


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: DB):
    if err := validate_password_strength(body.password):
        raise HTTPException(status_code=422, detail=err)
    tok = db.scalar(select(EmailToken).where(EmailToken.token_hash == sha256_hex(body.token), EmailToken.purpose == "reset", EmailToken.used == False))  # noqa: E712
    if not tok or tok.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        raise HTTPException(status_code=400, detail="Reset link is invalid or expired.")
    user = db.get(User, tok.user_id)
    user.hashed_password = hash_password(body.password)
    tok.used = True
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked == False)).all():  # noqa: E712
        s.revoked = True
    audit(db, request, user.id, "auth.password_reset")
    db.commit()
    return {"ok": True}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: CurrentUser, request: Request, db: DB):
    if not user.hashed_password or not verify_password(body.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if err := validate_password_strength(body.new_password):
        raise HTTPException(status_code=422, detail=err)
    user.hashed_password = hash_password(body.new_password)
    audit(db, request, user.id, "auth.password_changed")
    db.commit()
    return {"ok": True}


# ---- Google OAuth (authorization-code flow, PKCE handled on the client) ----
@router.get("/google/url")
def google_url(redirect_uri: str):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=404, detail="Google sign-in is not configured.")
    from urllib.parse import urlencode

    params = {"client_id": settings.GOOGLE_CLIENT_ID, "redirect_uri": redirect_uri, "response_type": "code", "scope": "openid email profile", "access_type": "online", "prompt": "select_account"}
    return {"url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)}


@router.post("/google", response_model=TokenOut)
def google_login(body: GoogleIn, request: Request, response: Response, db: DB):
    _rate(request, "google")
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=404, detail="Google sign-in is not configured.")
    try:
        tok = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={"code": body.code, "client_id": settings.GOOGLE_CLIENT_ID, "client_secret": settings.GOOGLE_CLIENT_SECRET, "redirect_uri": body.redirect_uri, "grant_type": "authorization_code"},
            timeout=15,
        )
        tok.raise_for_status()
        info = httpx.get("https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {tok.json()['access_token']}"}, timeout=15)
        info.raise_for_status()
        profile = info.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Google sign-in failed.")
    sub, email = profile.get("sub"), (profile.get("email") or "").lower()
    if not sub or not email or not profile.get("email_verified", False):
        raise HTTPException(status_code=400, detail="Google account email is not verified.")
    user = db.scalar(select(User).where(User.google_sub == sub)) or db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, full_name=profile.get("name", ""), is_verified=True, google_sub=sub, data_mode="demo")
        db.add(user)
        db.flush()
        audit(db, request, user.id, "auth.register_google")
    else:
        user.google_sub = user.google_sub or sub
        user.is_verified = True
    audit(db, request, user.id, "auth.login_google")
    return issue_session(db, request, response, user)


# ---- Two-factor authentication ------------------------------------------
@router.post("/2fa/setup")
def totp_setup(user: CurrentUser, db: DB):
    import pyotp

    if user.totp_enabled:
        raise HTTPException(status_code=400, detail="2FA is already enabled.")
    secret = pyotp.random_base32()
    user.totp_secret_enc = encrypt_text(secret)
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="InvestOS")
    return {"secret": secret, "otpauth_uri": uri}


@router.post("/2fa/enable")
def totp_enable(body: TotpVerifyIn, user: CurrentUser, request: Request, db: DB):
    import pyotp

    if not user.totp_secret_enc:
        raise HTTPException(status_code=400, detail="Run setup first.")
    if not pyotp.TOTP(decrypt_text(user.totp_secret_enc)).verify(body.code, valid_window=1):
        raise HTTPException(status_code=400, detail="Invalid code.")
    user.totp_enabled = True
    audit(db, request, user.id, "auth.2fa_enabled")
    db.commit()
    return {"ok": True}


@router.post("/2fa/disable")
def totp_disable(body: TotpVerifyIn, user: CurrentUser, request: Request, db: DB):
    import pyotp

    if not user.totp_enabled:
        return {"ok": True}
    if not pyotp.TOTP(decrypt_text(user.totp_secret_enc)).verify(body.code, valid_window=1):
        raise HTTPException(status_code=400, detail="Invalid code.")
    user.totp_enabled = False
    user.totp_secret_enc = None
    audit(db, request, user.id, "auth.2fa_disabled")
    db.commit()
    return {"ok": True}


# ---- Sessions ------------------------------------------------------------
@router.get("/sessions")
def list_sessions(user: CurrentUser, request: Request, db: DB):
    rows = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked == False).order_by(UserSession.created_at.desc())).all()  # noqa: E712
    current = getattr(request.state, "session_id", None)
    return [{"id": s.id, "user_agent": s.user_agent, "ip_address": s.ip_address, "created_at": s.created_at.isoformat(), "expires_at": s.expires_at.isoformat(), "current": s.id == current} for s in rows]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(session_id: str, user: CurrentUser, request: Request, db: DB):
    s = db.get(UserSession, session_id)
    if not s or s.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    s.revoked = True
    audit(db, request, user.id, "auth.session_revoked", "session", session_id)
    db.commit()
    return Response(status_code=204)

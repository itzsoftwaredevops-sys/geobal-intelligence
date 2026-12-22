"""Authentication, session rotation, password recovery, and TOTP MFA routes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_identity import (
    AuthTokenResponse,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    MfaSetupResponse,
    MfaVerifyRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    UserSummary,
)
from app.core.logging import request_id_ctx
from app.core.rbac import AuthContext, get_auth_context, get_db_session
from app.core.security import (
    build_totp_uri,
    create_access_token,
    decrypt_mfa_secret,
    dummy_verify_password,
    encrypt_mfa_secret,
    enforce_rate_limit,
    generate_opaque_token,
    generate_totp_secret,
    hash_ip,
    hash_password,
    hash_token,
    verify_password,
    verify_totp_code,
)
from app.db.models import Session as AuthSession
from app.db.models import User
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "geobal_refresh_token"


def _to_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_number=user.phone_number,
        preferred_language=user.preferred_language,
        mfa_enabled=user.mfa_enabled,
        status=user.status,
        is_simulated=user.is_simulated,
        created_at=user.created_at,
    )


def _client_ip_hash(request: Request) -> str | None:
    ip = request.client.host if request.client else None
    return hash_ip(ip, request.app.state.settings.secret_key)


def _set_refresh_cookie(response: Response, raw_token: str, request: Request) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_ttl_days * 86400,
        path="/api/v1/auth",
    )


def _revoke_all_user_sessions(db: Session, user_id: UUID) -> int:
    now = datetime.now(UTC)
    sessions = db.scalars(
        sa.select(AuthSession).where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
    ).all()
    for sess in sessions:
        sess.revoked_at = now
    return len(sessions)


def _issue_session_tokens(
    db: Session,
    user: User,
    request: Request,
    response: Response,
    *,
    mfa_verified: bool,
    device_info: str | None = None,
) -> AuthTokenResponse:
    settings = request.app.state.settings
    raw_refresh = generate_opaque_token()
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days)
    auth_session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        device_info=device_info,
        ip_hash=_client_ip_hash(request),
        expires_at=expires_at,
    )
    db.add(auth_session)
    db.flush()

    access_token, expires_in = create_access_token(
        user.id,
        settings,
        mfa_verified=mfa_verified,
        session_id=auth_session.id,
    )
    _set_refresh_cookie(response, raw_refresh, request)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
        mfa_verified=mfa_verified,
        user=_to_user_summary(user),
    )


@router.post("/register", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db_session),
) -> UserSummary:
    settings = request.app.state.settings
    enforce_rate_limit(
        request.app.state.cache,
        f"auth:register:{_client_ip_hash(request) or 'unknown'}",
        settings.auth_rate_limit_max_attempts,
        settings.auth_rate_limit_window_seconds,
    )
    normalized_email = payload.email.lower().strip()
    existing = db.scalar(sa.select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        phone_number=payload.phone_number,
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        status="ACTIVE",
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request_id=request_id_ctx.get(),
        ip_hash=_client_ip_hash(request),
    )
    db.commit()
    db.refresh(user)
    return _to_user_summary(user)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db_session),
) -> AuthTokenResponse:
    settings = request.app.state.settings
    normalized_email = payload.email.lower().strip()
    ip_hash = _client_ip_hash(request)
    enforce_rate_limit(
        request.app.state.cache,
        f"auth:login:{ip_hash or 'unknown'}:{hash_token(normalized_email)[:16]}",
        settings.auth_rate_limit_max_attempts,
        settings.auth_rate_limit_window_seconds,
    )

    user = db.scalar(sa.select(User).where(User.email == normalized_email))
    if user is None or user.status != "ACTIVE":
        dummy_verify_password(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            request_id=request_id_ctx.get(),
            ip_hash=ip_hash,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    mfa_verified = False
    if user.mfa_enabled:
        if not payload.totp_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA_CODE_REQUIRED: Provide your 6-digit authenticator code.",
            )
        if not user.mfa_secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA configuration error. Contact administrator.",
            )
        secret = decrypt_mfa_secret(user.mfa_secret_encrypted, settings.secret_key)
        if not verify_totp_code(secret, payload.totp_code):
            record_audit_event(
                db,
                action="auth.mfa_login_failed",
                resource_type="user",
                resource_id=user.id,
                actor_user_id=user.id,
                request_id=request_id_ctx.get(),
                ip_hash=ip_hash,
                commit=True,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code.",
            )
        mfa_verified = True

    tokens = _issue_session_tokens(
        db,
        user,
        request,
        response,
        mfa_verified=mfa_verified,
        device_info=payload.device_info,
    )
    record_audit_event(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request_id=request_id_ctx.get(),
        ip_hash=ip_hash,
        metadata={"mfa_verified": mfa_verified},
    )
    db.commit()
    return tokens


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db_session),
) -> AuthTokenResponse:
    raw_token = (
        payload.refresh_token if payload and payload.refresh_token else None
    ) or request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required.",
        )

    token_digest = hash_token(raw_token)
    existing = db.scalar(
        sa.select(AuthSession).where(AuthSession.refresh_token_hash == token_digest)
    )
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    if existing.revoked_at is not None:
        # Refresh token reuse detected — revoke entire session family for this user.
        revoked_count = _revoke_all_user_sessions(db, existing.user_id)
        record_audit_event(
            db,
            action="auth.refresh_reuse_detected",
            resource_type="session",
            resource_id=existing.id,
            actor_user_id=existing.user_id,
            request_id=request_id_ctx.get(),
            ip_hash=_client_ip_hash(request),
            metadata={"revoked_sessions": revoked_count},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. All sessions revoked.",
        )

    expires = existing.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired.",
        )

    user = db.get(User, existing.user_id)
    if user is None or user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or unavailable.",
        )

    existing.revoked_at = datetime.now(UTC)
    tokens = _issue_session_tokens(
        db,
        user,
        request,
        response,
        mfa_verified=user.mfa_enabled,
        device_info=existing.device_info,
    )
    record_audit_event(
        db,
        action="auth.refresh",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request_id=request_id_ctx.get(),
        ip_hash=_client_ip_hash(request),
    )
    db.commit()
    return tokens


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    payload: LogoutRequest | None = None,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> MessageResponse:
    now = datetime.now(UTC)
    if auth.session_id is not None:
        sess = db.get(AuthSession, auth.session_id)
        if sess is not None and sess.revoked_at is None:
            sess.revoked_at = now

    raw_refresh = (
        payload.refresh_token if payload and payload.refresh_token else None
    ) or request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_refresh:
        refresh_sess = db.scalar(
            sa.select(AuthSession).where(
                AuthSession.refresh_token_hash == hash_token(raw_refresh),
                AuthSession.user_id == auth.user.id,
            )
        )
        if refresh_sess is not None and refresh_sess.revoked_at is None:
            refresh_sess.revoked_at = now

    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")
    record_audit_event(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=auth.user.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        ip_hash=_client_ip_hash(request),
    )
    db.commit()
    return MessageResponse(message="Logged out successfully.")


@router.post(
    "/password-reset",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db_session),
) -> MessageResponse:
    settings = request.app.state.settings
    ip_hash = _client_ip_hash(request)
    enforce_rate_limit(
        request.app.state.cache,
        f"auth:pwreset:{ip_hash or 'unknown'}",
        settings.auth_rate_limit_max_attempts,
        settings.auth_rate_limit_window_seconds,
    )
    normalized_email = payload.email.lower().strip()
    user = db.scalar(sa.select(User).where(User.email == normalized_email))
    if user is not None and user.status == "ACTIVE":
        raw_reset = generate_opaque_token()
        reset_digest = hash_token(raw_reset)
        request.app.state.cache.set(
            f"pwreset:{reset_digest}",
            str(user.id),
            ttl_seconds=settings.password_reset_ttl_minutes * 60,
        )
        record_audit_event(
            db,
            action="auth.password_reset_requested",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            request_id=request_id_ctx.get(),
            ip_hash=ip_hash,
            commit=True,
        )
    return MessageResponse(
        message=(
            "If an account with that email exists, "
            "password recovery instructions have been issued."
        )
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db_session),
) -> MessageResponse:
    cache_key = f"pwreset:{hash_token(payload.token)}"
    raw_user_id = request.app.state.cache.get(cache_key)
    if not raw_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = db.get(User, UUID(raw_user_id))
    if user is None or user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user.password_hash = hash_password(payload.new_password)
    request.app.state.cache.delete(cache_key)
    revoked_count = _revoke_all_user_sessions(db, user.id)
    record_audit_event(
        db,
        action="auth.password_reset_confirmed",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request_id=request_id_ctx.get(),
        ip_hash=_client_ip_hash(request),
        metadata={"revoked_sessions": revoked_count},
    )
    db.commit()
    return MessageResponse(message="Password updated and existing sessions revoked.")


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def mfa_setup(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> MfaSetupResponse:
    secret = generate_totp_secret()
    auth.user.mfa_secret_encrypted = encrypt_mfa_secret(
        secret, request.app.state.settings.secret_key
    )
    record_audit_event(
        db,
        action="auth.mfa_setup",
        resource_type="user",
        resource_id=auth.user.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        ip_hash=_client_ip_hash(request),
    )
    db.commit()
    return MfaSetupResponse(
        secret=secret,
        provisioning_uri=build_totp_uri(auth.user.email, secret),
    )


@router.post("/mfa/verify", response_model=AuthTokenResponse)
def mfa_verify(
    payload: MfaVerifyRequest,
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AuthTokenResponse:
    settings = request.app.state.settings
    enforce_rate_limit(
        request.app.state.cache,
        f"auth:mfa:{auth.user.id}",
        settings.auth_rate_limit_max_attempts,
        settings.auth_rate_limit_window_seconds,
    )
    if not auth.user.mfa_secret_encrypted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA setup has not been initiated.",
        )

    secret = decrypt_mfa_secret(auth.user.mfa_secret_encrypted, settings.secret_key)
    if not verify_totp_code(secret, payload.totp_code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid MFA code.",
        )

    auth.user.mfa_enabled = True
    if auth.session_id is not None:
        old_sess = db.get(AuthSession, auth.session_id)
        if old_sess is not None and old_sess.revoked_at is None:
            old_sess.revoked_at = datetime.now(UTC)

    tokens = _issue_session_tokens(db, auth.user, request, response, mfa_verified=True)
    record_audit_event(
        db,
        action="auth.mfa_verified",
        resource_type="user",
        resource_id=auth.user.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        ip_hash=_client_ip_hash(request),
    )
    db.commit()
    return tokens

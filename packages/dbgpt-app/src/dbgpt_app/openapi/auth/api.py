"""FastAPI routes for local email authentication and administration."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from dbgpt.storage.metadata import db

from .models import AuthUserEntity
from .schemas import (
    InitialPasswordChangeRequest,
    InviteUserRequest,
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    TemporaryPasswordResponse,
    UserResponse,
)
from .service import AuthError, AuthService

router = APIRouter(prefix="/v1/auth", tags=["Auth"])
admin_router = APIRouter(prefix="/v1/admin/users", tags=["AuthAdmin"])
service = AuthService()


def configure_service(config) -> None:
    """Replace the router service with the runtime authentication configuration."""
    global service
    service = AuthService(config)


def _user_response(user, password_change_required: bool = False) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        status=user.status,
        password_change_required=password_change_required,
    )


def _session_user(session, token: str):
    try:
        return service._find_session_user(session, token)[1]
    except AuthError as exc:
        raise HTTPException(
            status_code=401, detail={"code": "UNAUTHENTICATED", "message": str(exc)}
        ) from exc


def _require_admin_user(user: AuthUserEntity) -> None:
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail={
                "code": "FORBIDDEN",
                "message": "Administrator permission required",
            },
        )


def _cookie_token(request: Request) -> str:
    token = request.cookies.get(service.config.cookie_name)
    if not token:
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHENTICATED", "message": "Login required"},
        )
    return token


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response, request: Request):
    try:
        with db.session() as session:
            user, token, must_change = service.authenticate(
                session,
                email=payload.email,
                password=payload.password,
                client_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
            response.set_cookie(
                service.config.cookie_name,
                token,
                httponly=service.config.cookie_http_only,
                secure=service.config.cookie_secure,
                samesite=service.config.cookie_same_site,
                domain=service.config.cookie_domain or None,
            )
            return LoginResponse(
                user=_user_response(user, must_change),
                password_change_required=must_change,
            )
    except AuthError as exc:
        raise HTTPException(
            status_code=401, detail={"code": "AUTH_FAILED", "message": str(exc)}
        ) from exc


@router.get("/me", response_model=UserResponse)
def me(request: Request):
    with db.session() as session:
        user = _session_user(session, _cookie_token(request))
        return _user_response(user, False)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    dbgpt_session = _cookie_token(request)
    with db.session() as session:
        try:
            service.logout(session, token=dbgpt_session)
        except AuthError:
            pass
    response.delete_cookie(service.config.cookie_name)


@router.post("/password/initial-change", response_model=UserResponse)
def initial_change(
    payload: InitialPasswordChangeRequest, request: Request, response: Response
):
    dbgpt_session = _cookie_token(request)
    try:
        with db.session() as session:
            user, token = service.initial_password_change(
                session, token=dbgpt_session, new_password=payload.new_password
            )
            response.set_cookie(
                service.config.cookie_name,
                token,
                httponly=service.config.cookie_http_only,
                secure=service.config.cookie_secure,
                samesite=service.config.cookie_same_site,
                domain=service.config.cookie_domain or None,
            )
            return _user_response(user)
    except AuthError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "PASSWORD_CHANGE_FAILED", "message": str(exc)},
        ) from exc


@router.post("/password/change", response_model=UserResponse)
def change_password(
    payload: PasswordChangeRequest, request: Request, response: Response
):
    dbgpt_session = _cookie_token(request)
    try:
        with db.session() as session:
            user, token = service.change_password(
                session,
                token=dbgpt_session,
                current_password=payload.current_password,
                new_password=payload.new_password,
                client_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
            response.set_cookie(
                service.config.cookie_name,
                token,
                httponly=service.config.cookie_http_only,
                secure=service.config.cookie_secure,
                samesite=service.config.cookie_same_site,
                domain=service.config.cookie_domain or None,
            )
            return _user_response(user)
    except AuthError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "PASSWORD_CHANGE_FAILED",
                "message": "Password change failed",
            },
        ) from exc


@admin_router.post("", response_model=TemporaryPasswordResponse)
def invite(payload: InviteUserRequest, request: Request):
    dbgpt_session = _cookie_token(request)
    with db.session() as session:
        actor = _session_user(session, dbgpt_session)
        _require_admin_user(actor)
        try:
            user, temporary_password = service.invite_user(
                session,
                actor=actor,
                email=payload.email,
                display_name=payload.display_name,
                role=payload.role,
            )
            result = TemporaryPasswordResponse(
                **_user_response(user).model_dump(),
                temporary_password=temporary_password,
            )
            return result
        except AuthError as exc:
            raise HTTPException(
                status_code=400, detail={"code": "INVITE_FAILED", "message": str(exc)}
            ) from exc


@admin_router.get("", response_model=list[UserResponse])
def list_users(request: Request):
    """List users for the administrator console without exposing credentials."""
    token = _cookie_token(request)
    with db.session() as session:
        actor = _session_user(session, token)
        _require_admin_user(actor)
        users = session.scalars(
            select(AuthUserEntity).order_by(AuthUserEntity.created_at.desc())
        ).all()
        return [_user_response(user, False) for user in users]


def _admin_action(token: str, user_id: str, action: str):
    with db.session() as session:
        actor = _session_user(session, token)
        _require_admin_user(actor)
        try:
            result = getattr(service, action)(session, actor=actor, user_id=user_id)
            if isinstance(result, tuple):
                user, temporary_password = result
                return TemporaryPasswordResponse(
                    **_user_response(user).model_dump(),
                    temporary_password=temporary_password,
                )
            return _user_response(result)
        except AuthError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "ADMIN_ACTION_FAILED", "message": str(exc)},
            ) from exc


@admin_router.post("/{user_id}/reset-password")
def reset_password(user_id: str, request: Request):
    return _admin_action(_cookie_token(request), user_id, "reset_password")

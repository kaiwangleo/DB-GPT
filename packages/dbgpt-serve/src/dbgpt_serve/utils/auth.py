import logging
from typing import Optional

from fastapi import Cookie, Header, HTTPException, Request

from dbgpt._private.pydantic import BaseModel

logger = logging.getLogger(__name__)

_auth_config = None
_auth_service = None

class UserRequest(BaseModel):
    user_id: Optional[str] = None
    user_no: Optional[str] = None
    real_name: Optional[str] = None
    # same with user_id
    user_name: Optional[str] = None
    user_channel: Optional[str] = None
    role: Optional[str] = "normal"
    nick_name: Optional[str] = None
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    nick_name_like: Optional[str] = None


def configure_auth(config) -> None:
    """Configure request authentication after the application database is ready."""
    global _auth_config, _auth_service
    _auth_config = config
    if config and config.enabled:
        from dbgpt_app.openapi.auth.api import configure_service
        from dbgpt_app.openapi.auth.service import AuthService

        _auth_service = AuthService(config)
        configure_service(config)
    else:
        _auth_service = None


def _user_from_session(request: Request, token: Optional[str]) -> UserRequest:
    if not token or _auth_service is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHENTICATED", "message": "Login required"},
        )
    from dbgpt.storage.metadata import db

    if not db.is_initialized:
        raise HTTPException(
            status_code=503, detail="Authentication database is unavailable"
        )
    try:
        with db.session() as session:
            auth_session, user = _auth_service._find_session_user(session, token)
            return UserRequest(
                user_id=user.id,
                user_name=user.email,
                email=user.email,
                role=user.role,
                nick_name=user.display_name,
                real_name=user.display_name,
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Authentication failed: %s", exc)
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHENTICATED", "message": "Invalid or expired session"},
        ) from exc


def get_user_from_headers(
    request: Request,
    user_id: Optional[str] = Header(None),
    dbgpt_session: Optional[str] = Cookie(None),
):
    if _auth_config and _auth_config.enabled:
        configured_token = request.cookies.get(_auth_config.cookie_name)
        return _user_from_session(request, configured_token or dbgpt_session)
    try:
        # Mock User Info
        if user_id:
            return UserRequest(
                user_id=user_id, role="admin", nick_name=user_id, real_name=user_id
            )
        else:
            return UserRequest(
                user_id="001", role="admin", nick_name="dbgpt", real_name="dbgpt"
            )
    except Exception as e:
        logging.exception("Authentication failed!")
        raise Exception(f"Authentication failed. {str(e)}")

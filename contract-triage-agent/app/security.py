from __future__ import annotations

from fastapi import Header, HTTPException
from typing import Optional, Tuple
import jwt
from jwt import PyJWTError

from .settings import settings
from .supabase_client import get_supabase


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


async def authenticate(
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
) -> Tuple[Optional[str], str]:
    """
    Returns (user_id, auth_mode).

    auth_mode:
      - "user_jwt" if a Supabase JWT was provided & validated
      - "api_key" if X-API-Key matched
      - raises 401 otherwise
    """
    token = _extract_bearer(authorization)

    # 1) Prefer user JWT
    if token:
        user_id = await _verify_supabase_jwt(token)
        if user_id:
            return user_id, "user_jwt"

    # 2) Fallback: shared API key (server-to-server)
    if settings.api_key and x_api_key and x_api_key == settings.api_key:
        return None, "api_key"

    raise HTTPException(status_code=401, detail="Unauthorized")


async def _verify_supabase_jwt(token: str) -> Optional[str]:
    # If we have the JWT secret, verify locally.
    if settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"])
            sub = payload.get("sub")
            return sub if isinstance(sub, str) else None
        except PyJWTError:
            return None

    # Otherwise, ask Supabase Auth (requires network + service role key).
    try:
        sb = get_supabase()
        res = sb.auth.get_user(token)
        user = getattr(res, "user", None) or (res.get("user") if isinstance(res, dict) else None)
        if user and isinstance(user, dict):
            return user.get("id")
        if user and hasattr(user, "id"):
            return getattr(user, "id")
    except Exception:
        return None

    return None

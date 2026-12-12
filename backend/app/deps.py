import asyncio
import logging
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from .config import get_settings
from .principal import CurrentUser
from .util import db_message

logger = logging.getLogger("fieldnote.auth")


class AuthError(Exception):
    pass


def _verify(token: str) -> CurrentUser:
    from supabase import create_client

    settings = get_settings()
    client = create_client(settings.supabase_url, settings.supabase_anon_key)
    try:
        result = client.auth.get_user(token)
    except Exception as exc:
        raise AuthError(db_message(exc)) from exc
    user = getattr(result, "user", None)
    if not user:
        raise AuthError("Invalid session")
    metadata = user.user_metadata or {}
    return CurrentUser(
        id=str(user.id),
        email=user.email or "",
        token=token,
        full_name=metadata.get("full_name") or "",
    )


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
) -> CurrentUser:
    settings = get_settings()
    if not settings.supabase_enabled:
        return CurrentUser(id="demo-user", email="demo@fieldnote.local", demo=True, full_name="Demo")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in required")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required")
    try:
        return await asyncio.to_thread(_verify, token)
    except AuthError as exc:
        logger.info("Rejected session: %s", exc)
        raise HTTPException(status_code=401, detail="Invalid session") from exc

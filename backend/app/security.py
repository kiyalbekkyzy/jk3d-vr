"""Authentication and authorization.

Two kinds of callers send the X-API-Key header:
- the administrator (key from the API_KEY setting): manages designers, sees all projects;
- a designer (personal key issued by the administrator): sees only own projects.

Only a SHA-256 hash of a designer key is stored, so a database leak does not reveal keys.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import secrets

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models
from .config import get_settings
from .db import get_db


@dataclass
class Principal:
    role: str  # "admin" | "designer"
    designer: models.Designer | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def designer_id(self) -> str | None:
        return self.designer.id if self.designer else None


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def new_key() -> str:
    return "jk3d_" + secrets.token_urlsafe(32)


def require_api_key(x_api_key: str | None = Header(default=None), db: Session = Depends(get_db)) -> Principal:
    if not x_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing API key")
    if hmac.compare_digest(x_api_key, get_settings().api_key):
        return Principal("admin")
    designer = db.scalar(select(models.Designer).where(models.Designer.key_hash == hash_key(x_api_key)))
    if designer is None or not designer.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing API key")
    return Principal("designer", designer)


def require_admin(principal: Principal = Depends(require_api_key)) -> Principal:
    if not principal.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "administrator only")
    return principal


def guide_addon_active(principal: Principal) -> bool:
    if principal.is_admin:
        return True
    d = principal.designer
    if not d.guide_addon:
        return False
    if d.addon_until is None:
        return True
    until = d.addon_until if d.addon_until.tzinfo else d.addon_until.replace(tzinfo=timezone.utc)
    return until >= datetime.now(timezone.utc)


def require_guide_addon(principal: Principal = Depends(require_api_key)) -> Principal:
    """AI Guide is a paid add-on (FR-23): speech generation and voice need an active add-on."""
    if not guide_addon_active(principal):
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "AI Guide add-on is not active for this designer")
    return principal

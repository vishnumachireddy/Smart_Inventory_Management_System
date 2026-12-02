import time
from typing import List, Optional, Dict, Tuple
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.core.security import decode_token
from app.database.connection import get_db
from app.models.auth import User, UserRole, StoreMembership, Store

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# In-memory fast cache for User and Store resolution
_user_cache: Dict[int, Tuple[User, float]] = {}
_store_cache: Dict[Tuple[int, Optional[int]], Tuple[Store, float]] = {}
AUTH_CACHE_TTL = 60.0


def invalidate_auth_cache(user_id: Optional[int] = None) -> None:
    if user_id:
        _user_cache.pop(user_id, None)
        keys_to_remove = [k for k in _store_cache if k[0] == user_id]
        for k in keys_to_remove:
            _store_cache.pop(k, None)
    else:
        _user_cache.clear()
        _store_cache.clear()


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_token(token)
    if payload is None:
        raise credentials_exception
    user_id_str = payload.get("sub")
    token_type = payload.get("type")
    if user_id_str is None or token_type != "access":
        raise credentials_exception
    try:
        user_id = int(user_id_str)
    except ValueError:
        raise credentials_exception

    now = time.time()
    cached = _user_cache.get(user_id)
    if cached and (now - cached[1]) < AUTH_CACHE_TTL:
        user = cached[0]
        if payload.get("tv", 0) != getattr(user, "token_version", 0):
            _user_cache.pop(user_id, None)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked. Please sign in again.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return db.merge(user, load=False) if user not in db else user

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception
    if payload.get("tv", 0) != getattr(user, "token_version", 0):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if getattr(user, "requires_password_setup", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account activation pending. Set your password first."
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is deactivated.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    _user_cache[user_id] = (user, now)
    return user


class RoleChecker:
    def __init__(self, allowed_roles: List[UserRole]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        # Strictly enforce database role membership (no is_superuser cross-role bypass)
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: {[r.value for r in self.allowed_roles]}"
            )
        return current_user


# Convenience role dependencies (Strictly 3 roles: PLATFORM_ADMIN, MANAGER, STAFF)
require_platform_admin = RoleChecker([UserRole.PLATFORM_ADMIN])
require_manager = RoleChecker([UserRole.MANAGER])
require_any_role = RoleChecker([UserRole.MANAGER, UserRole.STAFF])


def get_current_store(
    x_store_id: Optional[str] = Header(None, alias="X-Store-Id"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Store:
    """
    Strictly enforces multi-tenant store isolation via explicit StoreMembership.
    Never trusts client-supplied X-Store-Id without verifying membership, and
    never falls back to unrelated stores.
    """
    if current_user.role == UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform Admins operate on platform-level endpoints, not tenant store ledgers."
        )

    target_id: Optional[int] = None
    if x_store_id is not None and x_store_id.strip() != "":
        try:
            target_id = int(x_store_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Store-Id header."
            )

    cache_key = (current_user.id, target_id)
    now = time.time()
    cached = _store_cache.get(cache_key)
    if cached and (now - cached[1]) < AUTH_CACHE_TTL:
        store = cached[0]
        return db.merge(store, load=False) if store not in db else store

    if target_id is not None:
        store = (
            db.query(Store)
            .join(StoreMembership, StoreMembership.store_id == Store.id)
            .filter(
                StoreMembership.user_id == current_user.id,
                StoreMembership.is_active == True,
                Store.id == target_id,
                Store.is_active == True
            )
            .first()
        )
        if not store:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to requested store."
            )
        _store_cache[cache_key] = (store, now)
        return store

    # Default membership store when no explicit header is supplied
    store = (
        db.query(Store)
        .join(StoreMembership, StoreMembership.store_id == Store.id)
        .filter(
            StoreMembership.user_id == current_user.id,
            StoreMembership.is_active == True,
            Store.is_active == True,
        )
        .order_by(StoreMembership.is_default.desc(), StoreMembership.id.asc())
        .first()
    )
    if store:
        _store_cache[cache_key] = (store, now)
        return store

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="User does not belong to any active store."
    )

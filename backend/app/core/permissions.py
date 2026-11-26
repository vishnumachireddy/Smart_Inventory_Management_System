from typing import List, Optional
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.core.security import decode_token
from app.database.connection import get_db
from app.models.auth import User, UserRole, StoreMembership, Store

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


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

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return user


class RoleChecker:
    def __init__(self, allowed_roles: List[UserRole]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        if current_user.is_superuser:
            return current_user
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: {[r.value for r in self.allowed_roles]}"
            )
        return current_user


# Convenience role dependencies
require_admin = RoleChecker([UserRole.ADMIN])
require_manager_or_admin = RoleChecker([UserRole.ADMIN, UserRole.MANAGER])
require_any_role = RoleChecker([UserRole.ADMIN, UserRole.MANAGER, UserRole.STAFF])


def get_current_store(
    x_store_id: Optional[str] = Header(None, alias="X-Store-Id"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Store:
    """
    Ensures strict multi-tenant isolation per store.
    If X-Store-Id header is provided, verifies user membership in that store.
    Otherwise falls back to the user's default store membership.
    """
    membership = None
    if x_store_id:
        try:
            store_id = int(x_store_id)
            membership = (
                db.query(StoreMembership)
                .filter(StoreMembership.user_id == current_user.id, StoreMembership.store_id == store_id)
                .first()
            )
        except ValueError:
            pass

    if not membership:
        # Fallback to default membership or first store membership
        membership = (
            db.query(StoreMembership)
            .filter(StoreMembership.user_id == current_user.id)
            .order_by(StoreMembership.is_default.desc(), StoreMembership.id.asc())
            .first()
        )

    if not membership:
        # If user is superuser and no store assigned, find or create default store
        if current_user.is_superuser or current_user.role == UserRole.ADMIN:
            default_store = db.query(Store).filter(Store.is_active == True).first()
            if default_store:
                return default_store
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not belong to any active store or requested store is unauthorized."
        )

    store = db.query(Store).filter(Store.id == membership.store_id, Store.is_active == True).first()
    if not store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Store not found or deactivated."
        )
    return store

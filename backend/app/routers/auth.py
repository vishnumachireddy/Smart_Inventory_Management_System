import time
from typing import List, Dict, Tuple, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.connection import get_db
from app.core.permissions import (
    get_current_user,
    get_current_store,
    require_manager,
    require_platform_admin,
    invalidate_auth_cache,
)
from app.core.rate_limit import auth_rate_limiter
from app.models.auth import User, Store, StoreMembership, UserRole, AuditLog
from app.models.sales import Sale, PaymentStatus
from app.models.catalog import Product
from app.schemas.auth import (
    UserCreate,
    UserLogin,
    Token,
    UserResponse,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    StoreResponse,
    StoreCreate,
    StoreUpdate,
    RefreshTokenRequest,
    AuditLogResponse,
    ManagerOverviewResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication & User Management"])

_user_enrich_cache: Dict[int, Tuple[dict, float]] = {}
_stores_cache: Dict[int, Tuple[List[dict], float]] = {}


def invalidate_user_enrich_cache(user_id: Optional[int] = None):
    if user_id:
        _user_enrich_cache.pop(user_id, None)
        _stores_cache.pop(user_id, None)
    else:
        _user_enrich_cache.clear()
        _stores_cache.clear()


def enrich_user_response(user: User, db: Session, force_refresh: bool = False) -> dict:
    now = time.time()
    if not force_refresh:
        cached = _user_enrich_cache.get(user.id)
        if cached and (now - cached[1]) < 60.0:
            return cached[0]

    memberships = (
        db.query(StoreMembership)
        .filter(StoreMembership.user_id == user.id, StoreMembership.is_active == True)
        .all()
    )
    store_ids = [m.store_id for m in memberships]
    stores = db.query(Store).filter(Store.id.in_(store_ids), Store.is_active == True).all() if store_ids else []

    data = {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "requires_password_setup": getattr(user, "requires_password_setup", False),
        "created_at": user.created_at,
        "stores": [StoreResponse.model_validate(s) for s in stores]
    }
    _user_enrich_cache[user.id] = (data, now)
    return data


@router.post("/register", status_code=status.HTTP_403_FORBIDDEN)
def register_disabled(user_in: UserCreate):
    """
    Direct unapproved store/admin registration is disabled.
    Applicants must submit a Store Onboarding Application via POST /api/v1/onboarding/apply.
    """
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Immediate self-registration is disabled. Please submit a Store Onboarding Application for Platform Admin review."
    )


@router.post("/login", response_model=Token, dependencies=[Depends(auth_rate_limiter)])
def login(creds: UserLogin, db: Session = Depends(get_db)):
    auth_data = AuthService.authenticate_user(db, creds)
    enriched = enrich_user_response(auth_data["user"], db)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.post("/staff-login", response_model=Token, dependencies=[Depends(auth_rate_limiter)])
def staff_login(creds: UserLogin, db: Session = Depends(get_db)):
    """Strict Staff Portal login: verifies credentials, store membership, and DB role == staff."""
    auth_data = AuthService.authenticate_portal_user(db, creds, UserRole.STAFF)
    enriched = enrich_user_response(auth_data["user"], db, force_refresh=True)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.post("/manager-login", response_model=Token, dependencies=[Depends(auth_rate_limiter)])
def manager_login(creds: UserLogin, db: Session = Depends(get_db)):
    """Strict Manager Portal login: verifies credentials, store membership, and DB role == manager."""
    auth_data = AuthService.authenticate_portal_user(db, creds, UserRole.MANAGER)
    enriched = enrich_user_response(auth_data["user"], db, force_refresh=True)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.post("/platform-login", response_model=Token, dependencies=[Depends(auth_rate_limiter)])
def platform_login(creds: UserLogin, db: Session = Depends(get_db)):
    """Strict Platform Admin Portal login: verifies credentials and DB role == platform_admin."""
    auth_data = AuthService.authenticate_portal_user(db, creds, UserRole.PLATFORM_ADMIN)
    enriched = enrich_user_response(auth_data["user"], db, force_refresh=True)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.post("/refresh", response_model=Token)
def refresh_token(req: RefreshTokenRequest, db: Session = Depends(get_db)):
    auth_data = AuthService.refresh_token(db, req.refresh_token)
    enriched = enrich_user_response(auth_data["user"], db)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return enrich_user_response(current_user, db)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    req: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = AuthService.update_profile(db, current_user, req)
    invalidate_auth_cache(current_user.id)
    invalidate_user_enrich_cache(current_user.id)
    return enrich_user_response(user, db, force_refresh=True)


@router.put("/change-password")
def change_password(
    req: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    AuthService.change_password(db, current_user, req)
    db.add(AuditLog(
        user_id=current_user.id,
        action="PASSWORD_CHANGED",
        entity_type="User",
        entity_id=str(current_user.id),
        details={"username": current_user.username}
    ))
    db.commit()
    return {"message": "Password changed successfully."}


@router.get("/stores", response_model=List[StoreResponse])
def get_user_stores(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Returns strictly the active stores to which the authenticated user belongs."""
    now = time.time()
    cached = _stores_cache.get(current_user.id)
    if cached and (now - cached[1]) < 60.0:
        return cached[0]

    if current_user.role == UserRole.PLATFORM_ADMIN:
        stores = db.query(Store).filter(Store.is_active == True).all()
    else:
        memberships = db.query(StoreMembership).filter(StoreMembership.user_id == current_user.id).all()
        store_ids = [m.store_id for m in memberships]
        stores = db.query(Store).filter(Store.id.in_(store_ids), Store.is_active == True).all() if store_ids else []

    _stores_cache[current_user.id] = (stores, now)
    return stores


@router.get("/manager/stores", response_model=List[StoreResponse])
def manager_list_own_stores(
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """Manager can view only stores they belong to."""
    memberships = db.query(StoreMembership).filter(StoreMembership.user_id == current_user.id).all()
    store_ids = [m.store_id for m in memberships]
    return db.query(Store).filter(Store.id.in_(store_ids)).order_by(Store.id.asc()).all() if store_ids else []


@router.post("/stores", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
def create_store(
    req: StoreCreate,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db)
):
    """Only Platform Admin can provision brand-new tenant Store entities."""
    store = AuthService.create_store(db, current_user, req)
    invalidate_user_enrich_cache()
    invalidate_auth_cache()
    return store


@router.put("/stores/{store_id}", response_model=StoreResponse)
def update_store(
    store_id: int,
    req: StoreUpdate,
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """Manager can update configuration ONLY for their own assigned store."""
    membership = db.query(StoreMembership).filter(
        StoreMembership.user_id == current_user.id,
        StoreMembership.store_id == store_id,
    ).first()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You can only modify configuration for your own store."
        )

    store = AuthService.update_store(db, current_user, store_id, req)
    invalidate_user_enrich_cache()
    invalidate_auth_cache()
    return store


@router.get("/manager/audit-logs", response_model=List[AuditLogResponse])
def get_store_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    action: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """Manager sees audit logs scoped strictly to their own store."""
    query = db.query(AuditLog).filter(AuditLog.store_id == store.id)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    logs = query.order_by(AuditLog.id.desc()).limit(limit).all()

    user_ids = {l.user_id for l in logs if l.user_id}
    users_map = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}

    return [
        {
            "id": l.id,
            "store_id": l.store_id,
            "store_name": store.name,
            "user_id": l.user_id,
            "user_name": users_map[l.user_id].full_name if l.user_id in users_map else "System",
            "user_email": users_map[l.user_id].email if l.user_id in users_map else None,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at
        }
        for l in logs
    ]


@router.get("/manager/overview", response_model=ManagerOverviewResponse)
def get_store_manager_overview(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """Manager sees metrics scoped strictly to their own store."""
    memberships = db.query(StoreMembership).filter(StoreMembership.store_id == store.id).all()
    user_ids = [m.user_id for m in memberships]
    users = db.query(User).filter(User.id.in_(user_ids), User.role != UserRole.PLATFORM_ADMIN).all() if user_ids else []

    total_users = len(users)
    active_users = sum(1 for u in users if u.is_active)
    manager_count = sum(1 for u in users if u.role == UserRole.MANAGER)
    staff_count = sum(1 for u in users if u.role == UserRole.STAFF)

    sales_stats = db.query(
        func.count(Sale.id),
        func.coalesce(func.sum(Sale.total_amount), 0.0)
    ).filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID).one()

    total_products = db.query(func.count(Product.id)).filter(Product.store_id == store.id).scalar() or 0
    recent_audit_count = db.query(func.count(AuditLog.id)).filter(AuditLog.store_id == store.id).scalar() or 0

    return {
        "total_stores": 1,
        "active_stores": 1 if store.is_active else 0,
        "total_users": total_users,
        "active_users": active_users,
        "manager_count": manager_count,
        "staff_count": staff_count,
        "total_revenue_all_stores": float(sales_stats[1] or 0.0),
        "total_sales_count": int(sales_stats[0] or 0),
        "total_products_all_stores": int(total_products),
        "recent_audit_count": int(recent_audit_count),
    }

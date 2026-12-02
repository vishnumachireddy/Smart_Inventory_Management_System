import secrets
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.connection import get_db
from app.core.permissions import require_platform_admin, invalidate_auth_cache
from app.core.rate_limit import onboarding_rate_limiter, activation_rate_limiter
from app.core.security import get_password_hash
from app.models.auth import (
    User,
    Store,
    StoreMembership,
    UserRole,
    AuditLog,
    OnboardingStatus,
    StoreApplication,
    AccountInvitation,
)
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch
from app.models.supplier import Supplier
from app.models.purchase import PurchaseOrder
from app.models.sales import Sale, PaymentStatus
from app.schemas.auth import PlatformUserCreate, PlatformUserUpdate
from app.schemas.onboarding import (
    StoreApplicationCreate,
    StoreApplicationSubmitResponse,
    StoreApplicationDecisionRequest,
    StoreApplicationRejectRequest,
    StoreApplicationInfoRequest,
    StoreApplicationResponse,
    StoreApplicationDetailResponse,
    ApproveApplicationResponse,
    InvitationVerifyResponse,
    AccountActivateRequest,
    AccountActivateResponse,
    PlatformDashboardResponse,
)
from app.services.onboarding_service import OnboardingService
from app.services.email_service import EmailService

router = APIRouter(prefix="", tags=["Store Onboarding & Platform Governance"])


# =============================================================================
# PUBLIC STORE ONBOARDING & ACCOUNT ACTIVATION ENDPOINTS
# =============================================================================

@router.post(
    "/onboarding/apply",
    response_model=StoreApplicationSubmitResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(onboarding_rate_limiter)],
)
def submit_store_application(req: StoreApplicationCreate, db: Session = Depends(get_db)):
    return OnboardingService.submit_application(db, req)


@router.get("/invitations/verify", response_model=InvitationVerifyResponse)
def verify_invitation_token(token: str = Query(..., min_length=16), db: Session = Depends(get_db)):
    return OnboardingService.verify_invitation(db, token)


@router.post(
    "/invitations/activate",
    response_model=AccountActivateResponse,
    dependencies=[Depends(activation_rate_limiter)],
)
def activate_invited_account(req: AccountActivateRequest, db: Session = Depends(get_db)):
    return OnboardingService.activate_account(db, req.token, req.password)


# =============================================================================
# PLATFORM ADMIN PORTAL ENDPOINTS (STRICT PLATFORM_ADMIN ONLY)
# =============================================================================

@router.get("/platform/dashboard", response_model=PlatformDashboardResponse)
def get_platform_dashboard(
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    from sqlalchemy import select
    from app.core.cache import backend_cache

    cache_key = "platform:dashboard"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    stats = db.execute(
        select(
            select(func.count(Store.id)).scalar_subquery(),
            select(func.count(Store.id)).where(Store.is_active == True).scalar_subquery(),
            select(func.count(StoreApplication.id)).where(StoreApplication.status == OnboardingStatus.PENDING).scalar_subquery(),
            select(func.count(StoreApplication.id)).where(StoreApplication.status == OnboardingStatus.UNDER_REVIEW).scalar_subquery(),
            select(func.count(StoreApplication.id)).where(StoreApplication.status == OnboardingStatus.INFORMATION_REQUESTED).scalar_subquery(),
            select(func.count(StoreApplication.id)).where(StoreApplication.status == OnboardingStatus.APPROVED).scalar_subquery(),
            select(func.count(StoreApplication.id)).where(StoreApplication.status == OnboardingStatus.REJECTED).scalar_subquery(),
            select(func.count(User.id)).where(User.role != UserRole.PLATFORM_ADMIN, User.is_active == True).scalar_subquery(),
        )
    ).one()

    recent_apps = db.query(StoreApplication).order_by(StoreApplication.id.desc()).limit(6).all()
    serialized_apps = OnboardingService.serialize_applications_batch(db, recent_apps)

    recent_logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(10).all()
    user_ids = {l.user_id for l in recent_logs if l.user_id}
    users_map = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}
    serialized_logs = [
        {
            "id": l.id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "actor_name": users_map.get(l.user_id, "Public Applicant" if l.entity_type == "StoreApplication" and "SUBMITTED" in l.action else "System"),
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in recent_logs
    ]

    result = {
        "total_stores": int(stats[0] or 0),
        "active_stores": int(stats[1] or 0),
        "pending_applications": int(stats[2] or 0),
        "under_review_applications": int(stats[3] or 0),
        "info_requested_applications": int(stats[4] or 0),
        "approved_applications": int(stats[5] or 0),
        "rejected_applications": int(stats[6] or 0),
        "total_active_store_accounts": int(stats[7] or 0),
        "recent_applications": serialized_apps,
        "recent_audit_logs": serialized_logs,
    }
    backend_cache.set(cache_key, result, ttl=20.0)
    return result


@router.get("/platform/applications", response_model=List[StoreApplicationResponse])
def list_platform_applications(
    status_filter: Optional[OnboardingStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    from app.core.cache import backend_cache

    cache_key = f"platform:apps:{status_filter.value if status_filter else ''}:{(search or '').strip().lower()}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    query = db.query(StoreApplication)
    if status_filter:
        query = query.filter(StoreApplication.status == status_filter)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            (StoreApplication.reference_code.ilike(s)) |
            (StoreApplication.store_name.ilike(s)) |
            (StoreApplication.owner_full_name.ilike(s)) |
            (StoreApplication.contact_email.ilike(s))
        )
    apps = query.order_by(StoreApplication.id.desc()).all()
    result = OnboardingService.serialize_applications_batch(db, apps)
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.get("/platform/applications/{app_id}", response_model=StoreApplicationDetailResponse)
def get_platform_application_detail(
    app_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    app = db.query(StoreApplication).filter(StoreApplication.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Store application not found.")

    data = OnboardingService.serialize_application(db, app)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.entity_type == "StoreApplication", AuditLog.entity_id == str(app.id))
        .order_by(AuditLog.id.desc())
        .all()
    )
    actor_ids = {l.user_id for l in logs if l.user_id}
    actors = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()} if actor_ids else {}

    data["audit_history"] = [
        {
            "id": l.id,
            "action": l.action,
            "actor_name": actors.get(l.user_id, "Applicant"),
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]

    pending_inv = (
        db.query(AccountInvitation)
        .filter(AccountInvitation.application_id == app.id, AccountInvitation.consumed_at.is_(None))
        .order_by(AccountInvitation.id.desc())
        .first()
    )
    data["pending_invitation_expires_at"] = pending_inv.expires_at if pending_inv else None
    return data


@router.post("/platform/applications/{app_id}/review", response_model=StoreApplicationResponse)
def mark_application_under_review(
    app_id: int,
    req: Optional[StoreApplicationDecisionRequest] = None,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return OnboardingService.transition_application(
        db, current_user, app_id, OnboardingStatus.UNDER_REVIEW, notes=req.notes if req else None
    )


@router.post("/platform/applications/{app_id}/request-info")
def request_application_information(
    app_id: int,
    req: StoreApplicationInfoRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return OnboardingService.transition_application(
        db, current_user, app_id, OnboardingStatus.INFORMATION_REQUESTED, notes=req.notes
    )


@router.post("/platform/applications/{app_id}/reject")
def reject_store_application(
    app_id: int,
    req: StoreApplicationRejectRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return OnboardingService.transition_application(
        db, current_user, app_id, OnboardingStatus.REJECTED, notes=req.reason
    )


@router.post("/platform/applications/{app_id}/approve", response_model=ApproveApplicationResponse)
def approve_store_application(
    app_id: int,
    req: Optional[StoreApplicationDecisionRequest] = None,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return OnboardingService.approve_application(db, current_user, app_id, notes=req.notes if req else None)


@router.get("/platform/stores")
def list_platform_stores(
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    from app.core.cache import backend_cache

    cache_key = "platform:stores"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    stores = db.query(Store).order_by(Store.id.asc()).all()
    user_counts = dict(
        db.query(StoreMembership.store_id, func.count(StoreMembership.id))
        .join(User, StoreMembership.user_id == User.id)
        .filter(StoreMembership.is_active == True, User.role != UserRole.PLATFORM_ADMIN)
        .group_by(StoreMembership.store_id)
        .all()
    )
    prod_counts = dict(
        db.query(Product.store_id, func.count(Product.id))
        .group_by(Product.store_id)
        .all()
    )
    mgr_rows = (
        db.query(StoreMembership.store_id, User.full_name, User.email)
        .join(User, StoreMembership.user_id == User.id)
        .filter(StoreMembership.is_active == True, User.role == UserRole.MANAGER)
        .order_by(StoreMembership.is_default.desc(), StoreMembership.id.asc())
        .all()
    )
    primary_mgr_by_store = {}
    for s_id, full_name, email in mgr_rows:
        if s_id not in primary_mgr_by_store:
            primary_mgr_by_store[s_id] = (full_name, email)

    results = []
    for s in stores:
        mgr_info = primary_mgr_by_store.get(s.id)
        results.append({
            "id": s.id,
            "name": s.name,
            "code": s.code,
            "email": s.email,
            "phone": s.phone,
            "address": s.address,
            "currency": s.currency,
            "tax_rate": s.tax_rate,
            "is_active": s.is_active,
            "created_at": s.created_at,
            "users_count": int(user_counts.get(s.id, 0)),
            "products_count": int(prod_counts.get(s.id, 0)),
            "owner_name": mgr_info[0] if mgr_info else "Unassigned",
            "owner_email": mgr_info[1] if mgr_info else None,
        })
    backend_cache.set(cache_key, results, ttl=20.0)
    return results


@router.get("/platform/stores/{store_id}")
def get_platform_store_detail(
    store_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    from app.core.cache import backend_cache

    cache_key = f"platform:store:{store_id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found.")

    memberships = (
        db.query(StoreMembership, User)
        .join(User, StoreMembership.user_id == User.id)
        .filter(
            StoreMembership.store_id == store.id,
            StoreMembership.is_active == True,
            User.role != UserRole.PLATFORM_ADMIN,
        )
        .order_by(User.id.asc())
        .all()
    )

    managers = []
    staff = []
    for m, u in memberships:
        entry = {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "username": u.username,
            "role": u.role.value if hasattr(u.role, "value") else str(u.role),
            "is_active": u.is_active,
            "requires_password_setup": getattr(u, "requires_password_setup", False),
            "created_at": u.created_at,
            "last_login": u.last_login,
            "is_default": m.is_default,
        }
        if u.role == UserRole.MANAGER:
            managers.append(entry)
        else:
            staff.append(entry)

    total_products = db.query(func.count(Product.id)).filter(Product.store_id == store.id).scalar() or 0
    low_stock_count = (
        db.query(func.count(Inventory.id))
        .join(Product, Inventory.product_id == Product.id)
        .filter(
            Product.store_id == store.id,
            (Inventory.quantity_on_hand - Inventory.quantity_reserved - Inventory.quantity_damaged) <= Product.min_stock_level,
        )
        .scalar()
        or 0
    )
    total_batches = db.query(func.count(StockBatch.id)).filter(StockBatch.store_id == store.id).scalar() or 0
    total_suppliers = db.query(func.count(Supplier.id)).filter(Supplier.store_id == store.id).scalar() or 0
    total_purchases = db.query(func.count(PurchaseOrder.id)).filter(PurchaseOrder.store_id == store.id).scalar() or 0
    sales_stats = db.query(
        func.count(Sale.id),
        func.coalesce(func.sum(Sale.total_amount), 0.0)
    ).filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID).one()

    linked_app = db.query(StoreApplication).filter(StoreApplication.approved_store_id == store.id).first()

    logs = db.query(AuditLog).filter(AuditLog.store_id == store.id).order_by(AuditLog.id.desc()).limit(15).all()
    actor_ids = {l.user_id for l in logs if l.user_id}
    actors = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()} if actor_ids else {}

    result = {
        "store": {
            "id": store.id,
            "name": store.name,
            "code": store.code,
            "email": store.email,
            "phone": store.phone,
            "address": store.address,
            "currency": store.currency,
            "tax_rate": store.tax_rate,
            "is_active": store.is_active,
            "created_at": store.created_at,
        },
        "application_reference": linked_app.reference_code if linked_app else None,
        "overview": {
            "total_accounts": len(managers) + len(staff),
            "managers_count": len(managers),
            "staff_count": len(staff),
            "total_products": int(total_products),
            "low_stock_products": int(low_stock_count),
            "total_batches": int(total_batches),
            "total_suppliers": int(total_suppliers),
            "total_purchases": int(total_purchases),
            "total_sales": int(sales_stats[0] or 0),
            "total_revenue": float(sales_stats[1] or 0.0),
        },
        "managers": managers,
        "staff": staff,
        "recent_audit_logs": [
            {
                "id": l.id,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "actor_name": actors.get(l.user_id, "System"),
                "details": l.details,
                "created_at": l.created_at,
            }
            for l in logs
        ],
    }
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.put("/platform/stores/{store_id}/status")
def toggle_platform_store_status(
    store_id: int,
    is_active: bool = Query(...),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    store = db.query(Store).filter(Store.id == store_id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found.")
    store.is_active = is_active
    db.add(AuditLog(
        store_id=store.id,
        user_id=current_user.id,
        action="PLATFORM_STORE_STATUS_UPDATED",
        entity_type="Store",
        entity_id=str(store.id),
        details={"store_code": store.code, "is_active": is_active}
    ))
    db.commit()
    from app.routers.auth import invalidate_user_enrich_cache
    from app.core.cache import backend_cache
    invalidate_auth_cache()
    invalidate_user_enrich_cache()
    backend_cache.invalidate_prefix("platform:")
    return {"message": f"Store '{store.name}' updated to {'active' if is_active else 'suspended'}."}


def _serialize_platform_user(db: Session, user: User) -> dict:
    memberships = (
        db.query(StoreMembership)
        .filter(StoreMembership.user_id == user.id, StoreMembership.is_active == True)
        .all()
    )
    store_ids = [m.store_id for m in memberships]
    stores = db.query(Store).filter(Store.id.in_(store_ids)).order_by(Store.id.asc()).all() if store_ids else []
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "is_active": user.is_active,
        "requires_password_setup": getattr(user, "requires_password_setup", False),
        "last_login": user.last_login,
        "created_at": user.created_at,
        "stores": [{"id": s.id, "name": s.name, "code": s.code, "is_active": s.is_active} for s in stores],
    }


def _assert_non_platform_user(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")
    if user.role == UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform Administrator accounts cannot be managed through ordinary user management."
        )
    return user


@router.get("/platform/users")
def list_platform_users(
    store_id: Optional[int] = Query(None),
    role: Optional[UserRole] = Query(None),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    """Lists all Store Managers and Staff across all registered stores."""
    from app.core.cache import backend_cache

    cache_key = f"platform:users:{store_id or ''}:{role.value if role else ''}:{(search or '').strip().lower()}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    query = db.query(User).filter(User.role != UserRole.PLATFORM_ADMIN)
    if role:
        query = query.filter(User.role == role)
    if store_id is not None:
        query = query.join(StoreMembership, StoreMembership.user_id == User.id).filter(
            StoreMembership.store_id == store_id,
            StoreMembership.is_active == True,
        )
    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter(
            (User.full_name.ilike(s)) |
            (User.email.ilike(s)) |
            (User.username.ilike(s))
        )
    users = query.order_by(User.id.asc()).all()

    memberships = db.query(StoreMembership).filter(StoreMembership.is_active == True).all()
    stores_map = {s.id: s for s in db.query(Store).all()}
    stores_by_user = {}
    for m in memberships:
        if m.store_id in stores_map:
            s = stores_map[m.store_id]
            stores_by_user.setdefault(m.user_id, []).append({
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "is_active": s.is_active,
            })

    result = [
        {
            "id": u.id,
            "email": u.email,
            "username": u.username,
            "full_name": u.full_name,
            "role": u.role.value if hasattr(u.role, "value") else str(u.role),
            "is_active": u.is_active,
            "requires_password_setup": getattr(u, "requires_password_setup", False),
            "last_login": u.last_login,
            "created_at": u.created_at,
            "stores": stores_by_user.get(u.id, []),
        }
        for u in users
    ]
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.post("/platform/users", status_code=status.HTTP_201_CREATED)
def create_platform_managed_user(
    req: PlatformUserCreate,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    """
    Platform Admin creates a MANAGER or STAFF user assigned to a specific store via single-use invitation.
    Strictly forbids creating PLATFORM_ADMIN accounts through ordinary user management.
    """
    if req.role == UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform Administrator creation is forbidden through ordinary user management."
        )

    store = db.query(Store).filter(Store.id == req.store_id).first()
    if not store:
        raise HTTPException(status_code=404, detail="Assigned store not found.")
    if not store.is_active:
        raise HTTPException(status_code=400, detail="Cannot assign accounts to a suspended store.")

    clean_email = req.email.strip().lower()
    clean_username = req.username.strip()

    dup = db.query(User).filter(
        (func.lower(User.email) == clean_email) | (func.lower(User.username) == clean_username.lower())
    ).first()
    if dup:
        raise HTTPException(status_code=400, detail="An account with this email or username already exists.")

    placeholder_secret = secrets.token_urlsafe(32)
    new_user = User(
        email=clean_email,
        username=clean_username,
        hashed_password=get_password_hash(placeholder_secret),
        full_name=req.full_name.strip(),
        role=req.role,
        is_active=False,
        is_superuser=False,
        requires_password_setup=True,
    )
    db.add(new_user)
    db.flush()

    db.add(StoreMembership(
        user_id=new_user.id,
        store_id=store.id,
        role=req.role,
        is_default=True,
    ))

    invitation, activation_url = OnboardingService.create_invitation(
        db=db,
        user=new_user,
        store_id=store.id,
        created_by_user_id=current_user.id,
        ttl_hours=48,
    )

    db.add(AuditLog(
        store_id=store.id,
        user_id=current_user.id,
        action="PLATFORM_USER_INVITED",
        entity_type="User",
        entity_id=str(new_user.id),
        details={"username": new_user.username, "email": new_user.email, "role": req.role.value, "store_id": store.id},
    ))
    db.commit()
    db.refresh(new_user)
    from app.core.cache import backend_cache
    backend_cache.invalidate_prefix("platform:")

    role_label = "Store Manager" if req.role == UserRole.MANAGER else "POS Staff"
    email_delivery = EmailService.send_activation_invitation(
        to_email=new_user.email,
        full_name=new_user.full_name,
        store_name=store.name,
        role_label=role_label,
        activation_url=activation_url,
    )

    out = _serialize_platform_user(db, new_user)
    out["activation_url"] = activation_url
    out["invitation_expires_at"] = invitation.expires_at
    out["email_delivery"] = email_delivery
    return out


@router.get("/platform/users/{user_id}")
def get_platform_user_detail(
    user_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    user = _assert_non_platform_user(db, user_id)
    return _serialize_platform_user(db, user)


@router.put("/platform/users/{user_id}")
def update_platform_managed_user(
    user_id: int,
    req: PlatformUserUpdate,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    """
    Platform Admin edits Manager/Staff profile, role (MANAGER <-> STAFF only), store assignment, and active status.
    """
    user = _assert_non_platform_user(db, user_id)

    if req.role == UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot promote any account to PLATFORM_ADMIN through ordinary user management."
        )

    changes = {}
    if req.email is not None:
        clean_email = req.email.strip().lower()
        if clean_email != user.email.lower():
            dup = db.query(User).filter(func.lower(User.email) == clean_email, User.id != user.id).first()
            if dup:
                raise HTTPException(status_code=400, detail="Email is already in use.")
            user.email = clean_email
            changes["email"] = clean_email

    if req.username is not None:
        clean_username = req.username.strip()
        if clean_username.lower() != user.username.lower():
            dup = db.query(User).filter(func.lower(User.username) == clean_username.lower(), User.id != user.id).first()
            if dup:
                raise HTTPException(status_code=400, detail="Username is already taken.")
            user.username = clean_username
            changes["username"] = clean_username

    if req.full_name is not None:
        clean_name = req.full_name.strip()
        if clean_name != user.full_name:
            user.full_name = clean_name
            changes["full_name"] = clean_name

    target_role = req.role or user.role
    if req.role is not None and req.role != user.role:
        if user.role == UserRole.MANAGER and req.role == UserRole.STAFF:
            OnboardingService.ensure_store_keeps_manager(db, user)
        changes["role"] = {"from": user.role.value, "to": req.role.value}
        user.role = req.role
        user.is_superuser = False

    if req.store_id is not None:
        target_store = db.query(Store).filter(Store.id == req.store_id).first()
        if not target_store:
            raise HTTPException(status_code=404, detail="Target store not found.")
        if not target_store.is_active:
            raise HTTPException(status_code=400, detail="Cannot assign users to a suspended store.")

        existing_mems = (
            db.query(StoreMembership)
            .filter(StoreMembership.user_id == user.id, StoreMembership.is_active == True)
            .all()
        )
        existing_store_ids = [m.store_id for m in existing_mems]
        if existing_store_ids != [target_store.id]:
            from datetime import datetime, timezone as tz

            if user.role == UserRole.MANAGER or target_role == UserRole.MANAGER:
                OnboardingService.ensure_store_keeps_manager(db, user, candidate_store_id=target_store.id)
            now_dt = datetime.now(tz.utc)
            for m in existing_mems:
                m.is_active = False
                m.is_default = False
                m.ended_at = now_dt
            db.flush()
            db.add(StoreMembership(
                user_id=user.id,
                store_id=target_store.id,
                role=target_role,
                is_default=True,
                is_active=True,
                started_at=now_dt,
            ))
            changes["store_id"] = req.store_id
        else:
            for m in existing_mems:
                m.role = target_role
    elif req.role is not None:
        for m in db.query(StoreMembership).filter(StoreMembership.user_id == user.id).all():
            m.role = target_role

    if req.is_active is not None and req.is_active != user.is_active:
        if req.is_active and getattr(user, "requires_password_setup", False):
            raise HTTPException(
                status_code=400,
                detail="User has not completed password activation via invitation link yet."
            )
        if not req.is_active:
            OnboardingService.ensure_store_keeps_manager(db, user)
        user.is_active = req.is_active
        changes["is_active"] = req.is_active

    primary_mem = db.query(StoreMembership).filter(StoreMembership.user_id == user.id).first()
    if changes:
        db.add(AuditLog(
            store_id=primary_mem.store_id if primary_mem else None,
            user_id=current_user.id,
            action="PLATFORM_USER_UPDATED",
            entity_type="User",
            entity_id=str(user.id),
            details={"username": user.username, "changes": changes},
        ))
        db.commit()
        db.refresh(user)
        from app.routers.auth import invalidate_user_enrich_cache
        from app.core.cache import backend_cache
        invalidate_auth_cache(user.id)
        invalidate_user_enrich_cache(user.id)
        backend_cache.invalidate_prefix("platform:")

    return _serialize_platform_user(db, user)


@router.put("/platform/users/{user_id}/status")
def toggle_platform_user_status(
    user_id: int,
    is_active: bool = Query(...),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    user = _assert_non_platform_user(db, user_id)
    if is_active and getattr(user, "requires_password_setup", False):
        raise HTTPException(status_code=400, detail="User has not completed password setup via invitation link yet.")
    if not is_active:
        OnboardingService.ensure_store_keeps_manager(db, user)

    user.is_active = is_active
    primary_mem = db.query(StoreMembership).filter(StoreMembership.user_id == user.id).first()
    db.add(AuditLog(
        store_id=primary_mem.store_id if primary_mem else None,
        user_id=current_user.id,
        action="PLATFORM_USER_STATUS_CHANGED",
        entity_type="User",
        entity_id=str(user.id),
        details={"username": user.username, "is_active": is_active},
    ))
    db.commit()
    from app.routers.auth import invalidate_user_enrich_cache
    from app.core.cache import backend_cache
    invalidate_auth_cache(user.id)
    invalidate_user_enrich_cache(user.id)
    backend_cache.invalidate_prefix("platform:")
    return {"message": f"Account '{user.username}' updated to {'active' if is_active else 'inactive'}.", "is_active": is_active}


@router.delete("/platform/users/{user_id}")
def delete_platform_managed_user(
    user_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account.")
    user = _assert_non_platform_user(db, user_id)
    primary_mem = db.query(StoreMembership).filter(StoreMembership.user_id == user.id).first()

    result = OnboardingService.safe_delete_or_archive_user(
        db=db,
        target_user=user,
        actor=current_user,
        store_id=primary_mem.store_id if primary_mem else None,
    )
    from app.routers.auth import invalidate_user_enrich_cache
    from app.core.cache import backend_cache
    invalidate_auth_cache(user_id)
    invalidate_user_enrich_cache(user_id)
    backend_cache.invalidate_prefix("platform:")
    return result

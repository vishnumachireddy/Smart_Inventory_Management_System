import secrets
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.connection import get_db
from app.core.permissions import require_manager, get_current_store, invalidate_auth_cache
from app.core.security import get_password_hash
from app.models.auth import User, StoreMembership, UserRole, Store, AuditLog, AccountInvitation
from app.models.inventory import StockMovement
from app.models.sales import Sale
from app.schemas.auth import (
    UserResponse,
    UserCreate,
    StaffUpdateRequest,
    StoreTeamResponse,
)
from app.schemas.staff_lifecycle import (
    PlatformStaffTransferRequest,
    StaffDeactivateRequest,
    StaffReactivateRequest,
)
from app.routers.auth import invalidate_user_enrich_cache
from app.services.onboarding_service import OnboardingService
from app.services.email_service import EmailService

router = APIRouter(prefix="/users", tags=["Manager Store Team Management"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_store_member_any_role_or_404(db: Session, store_id: int, target_user_id: int) -> User:
    user = (
        db.query(User)
        .join(StoreMembership, StoreMembership.user_id == User.id)
        .filter(
            User.id == target_user_id,
            StoreMembership.store_id == store_id,
            StoreMembership.is_active == True,
            User.role != UserRole.PLATFORM_ADMIN,
        )
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found in your store."
        )
    return user


def _assert_manageable_staff(db: Session, store_id: int, target_user_id: int) -> User:
    user = _get_store_member_any_role_or_404(db, store_id, target_user_id)
    if user.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers can only manage Staff accounts in their store. Other Manager accounts are read-only."
        )
    return user


def _serialize_staff_member(u: User, store: Store, extra: Optional[dict] = None) -> dict:
    data = {
        "id": u.id,
        "email": u.email,
        "username": u.username,
        "full_name": u.full_name,
        "phone": getattr(u, "phone", None),
        "employee_code": getattr(u, "employee_code", None),
        "role": u.role,
        "is_active": u.is_active,
        "is_superuser": False,
        "requires_password_setup": getattr(u, "requires_password_setup", False),
        "last_login": u.last_login,
        "deactivated_at": getattr(u, "deactivated_at", None),
        "deactivation_reason": getattr(u, "deactivation_reason", None),
        "reactivated_at": getattr(u, "reactivated_at", None),
        "created_at": u.created_at,
        "stores": [store],
    }
    if extra:
        data.update(extra)
    return data


@router.get("", response_model=StoreTeamResponse)
def list_store_team(
    search: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """
    Manager views:
    - Full management list of Staff belonging strictly to their store (with search/status filters).
    - Read-only basic identity (name & email) of other Managers in the same store.
    """
    query = (
        db.query(User)
        .join(StoreMembership, StoreMembership.user_id == User.id)
        .filter(
            StoreMembership.store_id == store.id,
            StoreMembership.is_active == True,
            User.role != UserRole.PLATFORM_ADMIN,
        )
    )
    store_users = query.order_by(User.id.asc()).all()

    term = search.strip().lower() if search and search.strip() else None
    staff_rows = [u for u in store_users if u.role == UserRole.STAFF]
    if term:
        staff_rows = [
            u
            for u in staff_rows
            if (
                term in (u.full_name or "").lower()
                or term in (u.email or "").lower()
                or term in (u.username or "").lower()
                or term in (getattr(u, "employee_code", None) or "").lower()
                or term in (getattr(u, "phone", None) or "").lower()
            )
        ]

    if status_filter == "active":
        staff_rows = [u for u in staff_rows if u.is_active and not getattr(u, "requires_password_setup", False)]
    elif status_filter == "inactive":
        staff_rows = [u for u in staff_rows if not u.is_active and not getattr(u, "requires_password_setup", False)]
    elif status_filter == "pending_activation":
        staff_rows = [u for u in staff_rows if getattr(u, "requires_password_setup", False)]

    staff_list = [_serialize_staff_member(u, store) for u in staff_rows]

    other_managers = [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
        }
        for u in store_users
        if u.role == UserRole.MANAGER and u.id != current_user.id
    ]

    return {
        "store": store,
        "staff": staff_list,
        "other_managers": other_managers,
    }


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_staff_account(
    user_in: UserCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """
    Manager creates a STAFF account strictly for their own store via a single-use invitation link.
    Cannot create MANAGER or PLATFORM_ADMIN accounts, and cannot assign another store.
    """
    if user_in.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers can only create Staff accounts. Manager or Platform Admin creation is restricted."
        )
    if user_in.store_id is not None and user_in.store_id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers cannot provision Staff accounts for another store."
        )

    clean_email = user_in.email.strip().lower()
    clean_username = user_in.username.strip()

    existing = db.query(User).filter(
        (func.lower(User.email) == clean_email) | (func.lower(User.username) == clean_username.lower())
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email or username already exists."
        )

    # Always require password setup via single-use hashed invitation token
    placeholder_pw = get_password_hash(secrets.token_urlsafe(32))
    user = User(
        email=clean_email,
        username=clean_username,
        hashed_password=placeholder_pw,
        full_name=user_in.full_name.strip(),
        role=UserRole.STAFF,
        is_active=False,
        is_superuser=False,
        requires_password_setup=True,
    )
    db.add(user)
    db.flush()

    db.add(StoreMembership(
        user_id=user.id,
        store_id=store.id,
        role=UserRole.STAFF,
        is_default=True,
    ))

    invitation, activation_url = OnboardingService.create_invitation(
        db=db,
        user=user,
        store_id=store.id,
        created_by_user_id=current_user.id,
        ttl_hours=48,
    )

    db.add(AuditLog(
        store_id=store.id,
        user_id=current_user.id,
        action="STAFF_INVITED_BY_MANAGER",
        entity_type="User",
        entity_id=str(user.id),
        details={"username": user.username, "email": user.email, "role": "staff", "store_id": store.id},
    ))

    db.commit()
    db.refresh(user)

    email_delivery = EmailService.send_activation_invitation(
        to_email=user.email,
        full_name=user.full_name,
        store_name=store.name,
        role_label="POS Staff",
        activation_url=activation_url,
    )

    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "is_superuser": False,
        "requires_password_setup": user.requires_password_setup,
        "last_login": user.last_login,
        "created_at": user.created_at,
        "stores": [store],
        "activation_url": activation_url,
        "invitation_expires_at": invitation.expires_at,
        "email_delivery": email_delivery,
    }


@router.get("/{user_id}", response_model=UserResponse)
def get_staff_detail(
    user_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """View detailed account info, activity counts, and audit history for a Staff member in the Manager's store."""
    user = _assert_manageable_staff(db, store.id, user_id)
    sales_count = int(
        db.query(func.count(Sale.id))
        .filter(Sale.store_id == store.id, Sale.cashier_user_id == user.id)
        .scalar()
        or 0
    )
    movements_count = int(
        db.query(func.count(StockMovement.id))
        .filter(StockMovement.store_id == store.id, StockMovement.performed_by_user_id == user.id)
        .scalar()
        or 0
    )
    logs = (
        db.query(AuditLog)
        .filter(
            AuditLog.store_id == store.id,
            AuditLog.entity_type == "User",
            AuditLog.entity_id == str(user.id),
        )
        .order_by(AuditLog.id.desc())
        .limit(15)
        .all()
    )
    return _serialize_staff_member(
        user,
        store,
        extra={
            "activity_summary": {
                "sales_processed": sales_count,
                "stock_movements_logged": movements_count,
            },
            "recent_audit_logs": [
                {
                    "id": l.id,
                    "action": l.action,
                    "actor_role": getattr(l, "actor_role", None),
                    "details": l.details,
                    "created_at": l.created_at,
                }
                for l in logs
            ],
        },
    )


@router.put("/{user_id}", response_model=UserResponse)
def update_staff_detail(
    user_id: int,
    req: StaffUpdateRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """
    Manager edits Staff profile fields (full_name, email, username) only.
    Role promotion and store reassignment are explicitly forbidden.
    """
    if req.role is not None and req.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers cannot change user roles or promote Staff to Manager."
        )
    if req.store_id is not None and req.store_id != store.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Managers cannot reassign Staff to another store."
        )

    user = _assert_manageable_staff(db, store.id, user_id)

    changes = {}
    if req.email is not None:
        clean_email = req.email.strip().lower()
        if clean_email != user.email.lower():
            dup = db.query(User).filter(func.lower(User.email) == clean_email, User.id != user.id).first()
            if dup:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is already in use.")
            user.email = clean_email
            changes["email"] = clean_email

    if req.username is not None:
        clean_username = req.username.strip()
        if clean_username.lower() != user.username.lower():
            dup = db.query(User).filter(func.lower(User.username) == clean_username.lower(), User.id != user.id).first()
            if dup:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username is already taken.")
            user.username = clean_username
            changes["username"] = clean_username

    if req.full_name is not None:
        clean_name = req.full_name.strip()
        if clean_name != user.full_name:
            user.full_name = clean_name
            changes["full_name"] = clean_name

    if changes:
        db.add(AuditLog(
            store_id=store.id,
            user_id=current_user.id,
            action="STAFF_UPDATED_BY_MANAGER",
            entity_type="User",
            entity_id=str(user.id),
            details={"username": user.username, "changes": changes},
        ))
        db.commit()
        db.refresh(user)
        invalidate_auth_cache(user.id)
        invalidate_user_enrich_cache(user.id)

    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "is_superuser": False,
        "requires_password_setup": getattr(user, "requires_password_setup", False),
        "last_login": user.last_login,
        "created_at": user.created_at,
        "stores": [store],
    }


def _apply_staff_deactivation(
    db: Session,
    user: User,
    store: Store,
    actor: User,
    reason: Optional[str] = None,
) -> dict:
    now = _utc_now()
    user.is_active = False
    user.token_version = getattr(user, "token_version", 0) + 1
    user.deactivated_at = now
    user.deactivated_by_user_id = actor.id
    user.deactivation_reason = reason.strip() if reason and reason.strip() else None

    # Expire any pending unused invitations
    pending_invs = (
        db.query(AccountInvitation)
        .filter(AccountInvitation.user_id == user.id, AccountInvitation.consumed_at.is_(None))
        .all()
    )
    for inv in pending_invs:
        inv.consumed_at = now

    db.add(
        AuditLog(
            store_id=store.id,
            user_id=actor.id,
            actor_role=actor.role.value,
            action="STAFF_DEACTIVATED",
            entity_type="User",
            entity_id=str(user.id),
            details={
                "username": user.username,
                "store_id": store.id,
                "reason": user.deactivation_reason,
                "sessions_revoked": True,
            },
        )
    )
    db.commit()
    invalidate_auth_cache(user.id)
    invalidate_user_enrich_cache(user.id)
    return {
        "message": f"Staff member '{user.username}' deactivated and active sessions revoked.",
        "is_active": False,
        "deactivated_at": user.deactivated_at,
        "deactivation_reason": user.deactivation_reason,
    }


def _apply_staff_reactivation(
    db: Session,
    user: User,
    store: Store,
    actor: User,
    require_password_reset: bool = False,
    notes: Optional[str] = None,
) -> dict:
    active_mem = (
        db.query(StoreMembership)
        .filter(
            StoreMembership.user_id == user.id,
            StoreMembership.store_id == store.id,
            StoreMembership.is_active == True,
        )
        .first()
    )
    if not active_mem:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Staff member no longer has an active membership at this store.",
        )

    now = _utc_now()
    user.token_version = getattr(user, "token_version", 0) + 1
    user.reactivated_at = now
    user.reactivated_by_user_id = actor.id

    email_delivery = None
    activation_url = None
    if require_password_reset:
        user.is_active = False
        user.requires_password_setup = True
        _, activation_url = OnboardingService.create_invitation(
            db=db,
            user=user,
            store_id=store.id,
            created_by_user_id=actor.id,
            ttl_hours=48,
        )
    else:
        if getattr(user, "requires_password_setup", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Staff member has not completed password setup via invitation link yet. Use require_password_reset=true to issue a new activation link.",
            )
        user.is_active = True

    db.add(
        AuditLog(
            store_id=store.id,
            user_id=actor.id,
            actor_role=actor.role.value,
            action="STAFF_REACTIVATED",
            entity_type="User",
            entity_id=str(user.id),
            details={
                "username": user.username,
                "store_id": store.id,
                "require_password_reset": require_password_reset,
                "notes": notes.strip() if notes and notes.strip() else None,
            },
        )
    )
    db.commit()
    invalidate_auth_cache(user.id)
    invalidate_user_enrich_cache(user.id)

    if require_password_reset and activation_url:
        email_delivery = EmailService.send_activation_invitation(
            to_email=user.email,
            full_name=user.full_name,
            store_name=store.name,
            role_label="POS Staff",
            activation_url=activation_url,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=user.email,
            email_type="STAFF_REACTIVATION_INVITE",
            subject=f"Activate Your StockSense POS Staff Account — {store.name}",
            delivery_result=email_delivery,
            related_entity_type="User",
            related_entity_id=str(user.id),
            triggered_by_user_id=actor.id,
        )
        db.commit()

    return {
        "message": (
            f"Staff member '{user.username}' reactivated with password verification required."
            if require_password_reset
            else f"Staff member '{user.username}' reactivated."
        ),
        "is_active": user.is_active,
        "requires_password_setup": user.requires_password_setup,
        "reactivated_at": user.reactivated_at,
        "email_delivery": email_delivery,
    }


@router.post("/{user_id}/deactivate")
def deactivate_staff_member(
    user_id: int,
    req: Optional[StaffDeactivateRequest] = None,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    """Manager deactivates a Staff member in their own store, revoking sessions & refresh tokens immediately."""
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account.")
    user = _assert_manageable_staff(db, store.id, user_id)
    return _apply_staff_deactivation(db, user, store, current_user, reason=req.reason if req else None)


@router.post("/{user_id}/reactivate")
def reactivate_staff_member(
    user_id: int,
    req: Optional[StaffReactivateRequest] = None,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    """Manager reactivates a previously deactivated Staff member belonging to their store."""
    user = _assert_manageable_staff(db, store.id, user_id)
    return _apply_staff_reactivation(
        db,
        user,
        store,
        current_user,
        require_password_reset=req.require_password_reset if req else False,
        notes=req.notes if req else None,
    )


@router.put("/{user_id}/status")
def toggle_staff_status(
    user_id: int,
    is_active: bool = Query(...),
    reason: Optional[str] = Query(None, max_length=500),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """Manager activates or deactivates a Staff member in their own store."""
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account.")
    user = _assert_manageable_staff(db, store.id, user_id)
    if not is_active:
        return _apply_staff_deactivation(db, user, store, current_user, reason=reason)
    return _apply_staff_reactivation(db, user, store, current_user, require_password_reset=False, notes=reason)


@router.put("/{user_id}/restore")
def reactivate_staff_account(
    user_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    return toggle_staff_status(user_id=user_id, is_active=True, store=store, current_user=current_user, db=db)


@router.put("/{user_id}/role")
def block_manager_role_change(
    user_id: int,
    role: UserRole = Query(...),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
):
    """Explicitly blocks any direct API role-change attempts by Managers."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Managers are not permitted to change user roles or promote Staff to Manager."
    )


@router.post("/{user_id}/transfer")
def block_manager_store_transfer(
    user_id: int,
    req: PlatformStaffTransferRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
):
    """Explicitly blocks Managers from transferring Staff across stores."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Store transfers require Platform Admin authorization. Managers cannot transfer Staff between stores."
    )


@router.delete("/{user_id}")
def delete_staff_account(
    user_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """
    Deletes a Staff account safely when no historical transactions exist, or
    archives/deactivates them when historical sales/inventory records reference them.
    """
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own account.")
    user = _assert_manageable_staff(db, store.id, user_id)

    result = OnboardingService.safe_delete_or_archive_user(
        db=db,
        target_user=user,
        actor=current_user,
        store_id=store.id,
    )
    invalidate_auth_cache(user_id)
    invalidate_user_enrich_cache(user_id)
    return result

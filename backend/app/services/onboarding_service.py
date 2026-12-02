import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, Dict, Any, List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.config import settings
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
from app.schemas.onboarding import StoreApplicationCreate
from app.services.email_service import EmailService


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _generate_application_ref(db: Session) -> str:
    date_part = _utc_now().strftime("%Y%m%d")
    for _ in range(10):
        rand_part = secrets.token_hex(3).upper()
        ref = f"APP-{date_part}-{rand_part}"
        exists = db.query(StoreApplication.id).filter(StoreApplication.reference_code == ref).first()
        if not exists:
            return ref
    return f"APP-{date_part}-{secrets.token_hex(5).upper()}"


def _generate_unique_store_code(db: Session) -> str:
    existing_codes = {row[0] for row in db.query(Store.code).all()}
    idx = db.query(func.count(Store.id)).scalar() or 0
    while True:
        idx += 1
        candidate = f"STR-{idx:03d}"
        if candidate not in existing_codes:
            return candidate


class OnboardingService:
    @staticmethod
    def submit_application(db: Session, req: StoreApplicationCreate) -> Dict[str, Any]:
        clean_biz_email = req.business_email.strip().lower()
        clean_contact_email = req.contact_email.strip().lower()
        clean_username = req.preferred_username.strip()
        clean_store_name = req.store_name.strip()

        # Check existing Users
        if db.query(User.id).filter(func.lower(User.email) == clean_contact_email).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An account with this owner contact email already exists."
            )
        if db.query(User.id).filter(func.lower(User.username) == clean_username.lower()).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This preferred username is already taken."
            )

        # Check existing non-rejected applications
        open_statuses = [
            OnboardingStatus.PENDING,
            OnboardingStatus.UNDER_REVIEW,
            OnboardingStatus.INFORMATION_REQUESTED,
            OnboardingStatus.APPROVED,
        ]
        dup_app = db.query(StoreApplication).filter(
            StoreApplication.status.in_(open_statuses),
            (
                (func.lower(StoreApplication.contact_email) == clean_contact_email) |
                (func.lower(StoreApplication.business_email) == clean_biz_email) |
                (func.lower(StoreApplication.preferred_username) == clean_username.lower()) |
                (func.lower(StoreApplication.store_name) == clean_store_name.lower())
            )
        ).first()
        if dup_app:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A store application matching these business or owner details already exists (Ref: {dup_app.reference_code})."
            )

        # Also check existing store names
        if db.query(Store.id).filter(func.lower(Store.name) == clean_store_name.lower()).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A retail store with this name is already registered on StockSense."
            )

        ref_code = _generate_application_ref(db)
        application = StoreApplication(
            reference_code=ref_code,
            store_name=clean_store_name,
            business_type=req.business_type.strip(),
            address=req.address.strip(),
            city=req.city.strip(),
            state=req.state.strip(),
            country=req.country.strip(),
            business_email=clean_biz_email,
            business_phone=req.business_phone.strip(),
            owner_full_name=req.owner_full_name.strip(),
            contact_email=clean_contact_email,
            contact_phone=req.contact_phone.strip(),
            preferred_username=clean_username,
            additional_info=req.additional_info.strip() if req.additional_info else None,
            status=OnboardingStatus.PENDING,
        )
        db.add(application)
        db.flush()

        db.add(AuditLog(
            action="STORE_APPLICATION_SUBMITTED",
            entity_type="StoreApplication",
            entity_id=str(application.id),
            details={"reference_code": ref_code, "store_name": clean_store_name, "contact_email": clean_contact_email}
        ))
        db.commit()
        db.refresh(application)
        from app.core.cache import backend_cache
        backend_cache.invalidate_prefix("platform:")

        email_delivery = EmailService.send_application_confirmation(
            to_email=clean_contact_email,
            owner_name=application.owner_full_name,
            store_name=application.store_name,
            reference_code=ref_code,
        )

        return {
            "reference_code": ref_code,
            "status": application.status,
            "store_name": application.store_name,
            "message": "Your store onboarding application has been submitted and is pending review by a StockSense Platform Administrator.",
            "email_delivery": email_delivery,
            "submitted_at": application.created_at,
        }

    @staticmethod
    def create_invitation(
        db: Session,
        user: User,
        store_id: Optional[int],
        application_id: Optional[int] = None,
        staff_request_id: Optional[int] = None,
        vacancy_application_id: Optional[int] = None,
        created_by_user_id: Optional[int] = None,
        ttl_hours: int = 48,
    ) -> Tuple[AccountInvitation, str]:
        now = _utc_now()
        # Invalidate any prior unused invitations for this user
        prior_invites = db.query(AccountInvitation).filter(
            AccountInvitation.user_id == user.id,
            AccountInvitation.consumed_at.is_(None),
        ).all()
        for inv in prior_invites:
            inv.consumed_at = now

        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_token(raw_token)
        expires_at = now + timedelta(hours=ttl_hours)

        invitation = AccountInvitation(
            user_id=user.id,
            store_id=store_id,
            application_id=application_id,
            staff_request_id=staff_request_id,
            vacancy_application_id=vacancy_application_id,
            email=user.email,
            token_hash=token_hash,
            expires_at=expires_at,
            created_by_user_id=created_by_user_id,
        )
        db.add(invitation)
        db.flush()

        base_url = settings.FRONTEND_BASE_URL.rstrip("/")
        activation_url = f"{base_url}/activate?token={raw_token}"
        return invitation, activation_url

    @staticmethod
    def verify_invitation(db: Session, raw_token: str) -> Dict[str, Any]:
        token_hash = _hash_token(raw_token.strip())
        inv = db.query(AccountInvitation).filter(AccountInvitation.token_hash == token_hash).first()
        if not inv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid activation token.")
        if inv.consumed_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This activation link has already been used.")
        if _ensure_aware(inv.expires_at) <= _utc_now():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This activation link has expired.")

        user = db.query(User).filter(User.id == inv.user_id).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invited account not found.")

        store = db.query(Store).filter(Store.id == inv.store_id).first() if inv.store_id else None
        return {
            "valid": True,
            "email": user.email,
            "full_name": user.full_name,
            "username": user.username,
            "role": user.role,
            "store_name": store.name if store else "StockSense Store",
            "expires_at": inv.expires_at,
        }

    @staticmethod
    def activate_account(db: Session, raw_token: str, password: str) -> Dict[str, Any]:
        token_hash = _hash_token(raw_token.strip())
        inv = db.query(AccountInvitation).filter(AccountInvitation.token_hash == token_hash).first()
        if not inv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid activation token.")
        if inv.consumed_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This activation link has already been used.")
        if _ensure_aware(inv.expires_at) <= _utc_now():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This activation link has expired.")

        user = db.query(User).filter(User.id == inv.user_id).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated account not found.")

        now = _utc_now()
        user.hashed_password = get_password_hash(password)
        user.is_active = True
        user.requires_password_setup = False
        user.token_version = getattr(user, "token_version", 0) + 1
        inv.consumed_at = now

        if getattr(inv, "staff_request_id", None):
            from app.models.auth import StaffRegistrationRequest

            staff_req = (
                db.query(StaffRegistrationRequest)
                .filter(StaffRegistrationRequest.id == inv.staff_request_id)
                .first()
            )
            if staff_req and staff_req.activated_at is None:
                staff_req.activated_at = now

        if getattr(inv, "vacancy_application_id", None):
            from app.models.auth import VacancyApplication

            vac_app = (
                db.query(VacancyApplication)
                .filter(VacancyApplication.id == inv.vacancy_application_id)
                .first()
            )
            if vac_app and vac_app.activated_at is None:
                vac_app.activated_at = now

        db.add(AuditLog(
            store_id=inv.store_id,
            user_id=user.id,
            actor_role=user.role.value,
            action="ACCOUNT_ACTIVATED",
            entity_type="User",
            entity_id=str(user.id),
            details={
                "username": user.username,
                "role": user.role.value,
                "staff_request_id": getattr(inv, "staff_request_id", None),
                "vacancy_application_id": getattr(inv, "vacancy_application_id", None),
            },
        ))
        db.commit()

        store = db.query(Store).filter(Store.id == inv.store_id).first() if inv.store_id else None
        role_label = "Store Manager" if user.role == UserRole.MANAGER else ("Platform Admin" if user.role == UserRole.PLATFORM_ADMIN else "POS Staff")
        act_delivery = EmailService.send_account_activated_confirmation_email(
            to_email=user.email,
            full_name=user.full_name,
            store_name=store.name if store else "StockSense",
            role_label=role_label,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=user.email,
            email_type="ACCOUNT_ACTIVATED_CONFIRMATION",
            subject=f"StockSense Account Activated — {store.name if store else 'StockSense'}",
            delivery_result=act_delivery,
            related_entity_type="VacancyApplication" if getattr(inv, "vacancy_application_id", None) else "User",
            related_entity_id=str(inv.vacancy_application_id or user.id),
            triggered_by_user_id=user.id,
        )
        db.commit()

        from app.core.permissions import invalidate_auth_cache
        from app.core.cache import backend_cache
        from app.routers.auth import invalidate_user_enrich_cache
        invalidate_auth_cache(user.id)
        invalidate_user_enrich_cache(user.id)
        backend_cache.invalidate_prefix("platform:")

        portal_map = {
            UserRole.MANAGER: "/manager/login",
            UserRole.STAFF: "/staff/login",
            UserRole.PLATFORM_ADMIN: "/platform/login",
        }
        return {
            "message": "Account activated successfully. You may now sign in with your password.",
            "role": user.role,
            "login_portal": portal_map.get(user.role, "/staff/login"),
        }

    @staticmethod
    def serialize_applications_batch(db: Session, apps: List[StoreApplication]) -> List[Dict[str, Any]]:
        if not apps:
            return []
        reviewer_ids = {a.reviewed_by_user_id for a in apps if a.reviewed_by_user_id}
        store_ids = {a.approved_store_id for a in apps if a.approved_store_id}
        reviewers = (
            {u.id: u for u in db.query(User).filter(User.id.in_(reviewer_ids)).all()}
            if reviewer_ids
            else {}
        )
        stores = (
            {s.id: s for s in db.query(Store).filter(Store.id.in_(store_ids)).all()}
            if store_ids
            else {}
        )
        out = []
        for app in apps:
            reviewer = reviewers.get(app.reviewed_by_user_id) if app.reviewed_by_user_id else None
            store = stores.get(app.approved_store_id) if app.approved_store_id else None
            out.append({
                "id": app.id,
                "reference_code": app.reference_code,
                "store_name": app.store_name,
                "business_type": app.business_type,
                "address": app.address,
                "city": app.city,
                "state": app.state,
                "country": app.country,
                "business_email": app.business_email,
                "business_phone": app.business_phone,
                "owner_full_name": app.owner_full_name,
                "contact_email": app.contact_email,
                "contact_phone": app.contact_phone,
                "preferred_username": app.preferred_username,
                "additional_info": app.additional_info,
                "status": app.status,
                "review_notes": app.review_notes,
                "reviewed_by_user_id": app.reviewed_by_user_id,
                "reviewed_by_name": reviewer.full_name if reviewer else None,
                "reviewed_at": app.reviewed_at,
                "approved_store_id": app.approved_store_id,
                "approved_store_code": store.code if store else None,
                "approved_user_id": app.approved_user_id,
                "created_at": app.created_at,
                "updated_at": app.updated_at,
            })
        return out

    @staticmethod
    def serialize_application(db: Session, app: StoreApplication) -> Dict[str, Any]:
        return OnboardingService.serialize_applications_batch(db, [app])[0]

    @staticmethod
    def approve_application(
        db: Session,
        platform_admin: User,
        app_id: int,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        approvable_statuses = {
            OnboardingStatus.PENDING,
            OnboardingStatus.UNDER_REVIEW,
            OnboardingStatus.INFORMATION_REQUESTED,
        }
        app = db.query(StoreApplication).filter(StoreApplication.id == app_id).first()
        if not app:
            raise HTTPException(status_code=404, detail="Store application not found.")
        if app.status not in approvable_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot approve application in status '{app.status.value}'."
            )

        # Duplicate business & account checks before provisioning
        if db.query(User.id).filter(func.lower(User.email) == app.contact_email.lower()).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user account with this contact email already exists."
            )
        if db.query(User.id).filter(func.lower(User.username) == app.preferred_username.lower()).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user account with this preferred username already exists."
            )
        if db.query(Store.id).filter(func.lower(Store.name) == app.store_name.lower()).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A store with this business name already exists."
            )

        try:
            # Create new isolated Store
            store_code = _generate_unique_store_code(db)
            full_address = f"{app.address}, {app.city}, {app.state}, {app.country}"
            new_store = Store(
                name=app.store_name,
                code=store_code,
                address=full_address,
                phone=app.business_phone,
                email=app.business_email,
                currency=settings.DEFAULT_CURRENCY,
                tax_rate=settings.DEFAULT_TAX_RATE,
                is_active=True,
            )
            db.add(new_store)
            db.flush()

            # Create Store Manager user awaiting secure password activation
            placeholder_secret = secrets.token_urlsafe(32)
            new_manager = User(
                email=app.contact_email,
                username=app.preferred_username,
                hashed_password=get_password_hash(placeholder_secret),
                full_name=app.owner_full_name,
                role=UserRole.MANAGER,
                is_active=False,
                is_superuser=False,
                requires_password_setup=True,
            )
            db.add(new_manager)
            db.flush()

            # Link Store Manager to their isolated store ONLY
            membership = StoreMembership(
                user_id=new_manager.id,
                store_id=new_store.id,
                role=UserRole.MANAGER,
                is_default=True,
            )
            db.add(membership)

            # Create single-use time-limited invitation link
            invitation, activation_url = OnboardingService.create_invitation(
                db=db,
                user=new_manager,
                store_id=new_store.id,
                application_id=app.id,
                created_by_user_id=platform_admin.id,
                ttl_hours=48,
            )

            now = _utc_now()
            app.status = OnboardingStatus.APPROVED
            app.reviewed_by_user_id = platform_admin.id
            app.reviewed_at = now
            app.review_notes = notes or "Approved by Platform Administrator."
            app.approved_store_id = new_store.id
            app.approved_user_id = new_manager.id

            db.add(AuditLog(
                store_id=new_store.id,
                user_id=platform_admin.id,
                action="STORE_APPLICATION_APPROVED",
                entity_type="StoreApplication",
                entity_id=str(app.id),
                details={
                    "reference_code": app.reference_code,
                    "store_code": new_store.code,
                    "store_name": new_store.name,
                    "manager_email": new_manager.email,
                    "notes": app.review_notes,
                }
            ))

            db.commit()
            db.refresh(app)
            db.refresh(new_store)
            db.refresh(new_manager)
            from app.core.cache import backend_cache
            backend_cache.invalidate_prefix("platform:")
        except Exception as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Approval transaction failed and was rolled back: {type(exc).__name__}"
            )

        email_delivery = EmailService.send_activation_invitation(
            to_email=new_manager.email,
            full_name=new_manager.full_name,
            store_name=new_store.name,
            role_label="Store Manager",
            activation_url=activation_url,
        )

        return {
            "application": OnboardingService.serialize_application(db, app),
            "store_id": new_store.id,
            "store_code": new_store.code,
            "store_name": new_store.name,
            "manager_user_id": new_manager.id,
            "manager_email": new_manager.email,
            "activation_url": activation_url,
            "expires_at": invitation.expires_at,
            "email_delivery": email_delivery,
        }

    @staticmethod
    def transition_application(
        db: Session,
        platform_admin: User,
        app_id: int,
        target_status: OnboardingStatus,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        app = db.query(StoreApplication).filter(StoreApplication.id == app_id).first()
        if not app:
            raise HTTPException(status_code=404, detail="Store application not found.")

        valid_transitions = {
            OnboardingStatus.PENDING: {OnboardingStatus.UNDER_REVIEW, OnboardingStatus.INFORMATION_REQUESTED, OnboardingStatus.REJECTED},
            OnboardingStatus.UNDER_REVIEW: {OnboardingStatus.INFORMATION_REQUESTED, OnboardingStatus.REJECTED},
            OnboardingStatus.INFORMATION_REQUESTED: {OnboardingStatus.UNDER_REVIEW, OnboardingStatus.REJECTED},
        }
        allowed = valid_transitions.get(app.status, set())
        if target_status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status transition from '{app.status.value}' to '{target_status.value}'."
            )

        app.status = target_status
        app.reviewed_by_user_id = platform_admin.id
        app.reviewed_at = _utc_now()
        if notes:
            app.review_notes = notes

        db.add(AuditLog(
            user_id=platform_admin.id,
            action=f"STORE_APPLICATION_{target_status.value}",
            entity_type="StoreApplication",
            entity_id=str(app.id),
            details={"reference_code": app.reference_code, "notes": notes}
        ))
        db.commit()
        db.refresh(app)
        from app.core.cache import backend_cache
        backend_cache.invalidate_prefix("platform:")

        email_delivery = None
        if target_status == OnboardingStatus.INFORMATION_REQUESTED:
            email_delivery = EmailService.send_info_request(
                to_email=app.contact_email,
                owner_name=app.owner_full_name,
                store_name=app.store_name,
                reference_code=app.reference_code,
                notes=notes or "Please provide additional business verification details.",
            )
        elif target_status == OnboardingStatus.REJECTED:
            email_delivery = EmailService.send_rejection_notice(
                to_email=app.contact_email,
                owner_name=app.owner_full_name,
                store_name=app.store_name,
                reference_code=app.reference_code,
                reason=notes or "Application did not meet verification requirements.",
            )

        data = OnboardingService.serialize_application(db, app)
        if email_delivery is not None:
            data["email_delivery"] = email_delivery
        return data

    @staticmethod
    def ensure_store_keeps_manager(db: Session, target_user: User, candidate_store_id: Optional[int] = None) -> None:
        """
        Business rule: An active store that has other team members (or operational records)
        must not lose its sole active Manager via demotion, reassignment, deactivation, or deletion.
        """
        if target_user.role != UserRole.MANAGER:
            return
        memberships = db.query(StoreMembership).filter(StoreMembership.user_id == target_user.id).all()
        for m in memberships:
            if candidate_store_id is not None and m.store_id == candidate_store_id:
                continue
            store = db.query(Store).filter(Store.id == m.store_id, Store.is_active == True).first()
            if not store:
                continue
            other_active_mgrs = (
                db.query(func.count(User.id))
                .join(StoreMembership, StoreMembership.user_id == User.id)
                .filter(
                    StoreMembership.store_id == store.id,
                    User.id != target_user.id,
                    User.role == UserRole.MANAGER,
                    User.is_active == True,
                )
                .scalar()
                or 0
            )
            if other_active_mgrs == 0:
                other_members = (
                    db.query(func.count(StoreMembership.id))
                    .filter(StoreMembership.store_id == store.id, StoreMembership.user_id != target_user.id)
                    .scalar()
                    or 0
                )
                if other_members > 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Cannot remove, demote, or deactivate the sole active Manager of '{store.name}' while other team members remain assigned. Assign another active Manager first."
                    )

    @staticmethod
    def safe_delete_or_archive_user(
        db: Session,
        target_user: User,
        actor: User,
        store_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Deletes a user cleanly if they have no historical operational ledger records,
        or deactivates & archives them safely when sales, movements, POs, or receipts reference them.
        """
        from app.models.sales import Sale, SaleReturn
        from app.models.inventory import StockMovement
        from app.models.purchase import PurchaseOrder, GoodsReceipt
        from app.models.intelligence import Notification

        OnboardingService.ensure_store_keeps_manager(db, target_user)

        has_ledger_refs = any([
            db.query(Sale.id).filter(Sale.cashier_user_id == target_user.id).first() is not None,
            db.query(SaleReturn.id).filter(SaleReturn.processed_by_user_id == target_user.id).first() is not None,
            db.query(StockMovement.id).filter(StockMovement.performed_by_user_id == target_user.id).first() is not None,
            db.query(PurchaseOrder.id).filter(PurchaseOrder.created_by_user_id == target_user.id).first() is not None,
            db.query(GoodsReceipt.id).filter(GoodsReceipt.received_by_user_id == target_user.id).first() is not None,
        ])

        now = _utc_now()
        # Expire any pending activation links regardless of archive vs purge
        pending_invs = db.query(AccountInvitation).filter(
            AccountInvitation.user_id == target_user.id,
            AccountInvitation.consumed_at.is_(None),
        ).all()
        for inv in pending_invs:
            inv.consumed_at = now

        target_username = target_user.username
        target_email = target_user.email
        target_id = target_user.id

        if has_ledger_refs:
            target_user.is_active = False
            db.add(AuditLog(
                store_id=store_id,
                user_id=actor.id,
                action="USER_ARCHIVED_FOR_RETENTION",
                entity_type="User",
                entity_id=str(target_id),
                details={"username": target_username, "email": target_email, "reason": "retained_for_operational_ledger"},
            ))
            db.commit()
            return {
                "id": target_id,
                "deleted": False,
                "archived": True,
                "is_active": False,
                "message": f"Account '{target_username}' was deactivated and archived (retained for historical sales/inventory records).",
            }

        # No operational ledger records -> safe to purge after preserving/detaching soft references
        db.query(AuditLog).filter(AuditLog.user_id == target_id).update({AuditLog.user_id: None})
        db.query(StoreApplication).filter(StoreApplication.approved_user_id == target_id).update({StoreApplication.approved_user_id: None})
        db.query(StoreApplication).filter(StoreApplication.reviewed_by_user_id == target_id).update({StoreApplication.reviewed_by_user_id: None})
        db.query(AccountInvitation).filter(AccountInvitation.created_by_user_id == target_id).update({AccountInvitation.created_by_user_id: None})
        db.query(Notification).filter(Notification.user_id == target_id).update({Notification.user_id: None})

        db.delete(target_user)
        db.flush()
        db.add(AuditLog(
            store_id=store_id,
            user_id=actor.id,
            action="USER_DELETED",
            entity_type="User",
            entity_id=str(target_id),
            details={"username": target_username, "email": target_email},
        ))
        db.commit()
        return {
            "id": target_id,
            "deleted": True,
            "archived": False,
            "is_active": False,
            "message": f"Account '{target_username}' deleted cleanly.",
        }

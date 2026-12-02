import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.cache import backend_cache
from app.core.config import settings
from app.core.permissions import invalidate_auth_cache
from app.core.security import get_password_hash
from app.models.auth import (
    AccountInvitation,
    AuditLog,
    EmailDeliveryLog,
    StaffEmailVerification,
    StaffRegistrationRequest,
    StaffRegistrationStatus,
    Store,
    StoreMembership,
    User,
    UserRole,
)
from app.routers.auth import invalidate_user_enrich_cache
from app.schemas.staff_lifecycle import (
    PlatformStaffBulkRequest,
    StaffRegistrationCreate,
)
from app.services.email_service import EmailService
from app.services.onboarding_service import OnboardingService

OTP_EXPIRY_MINUTES = 15
OTP_RESEND_COOLDOWN_SECONDS = 60
RETENTION_DAYS = 90
OPEN_OR_APPROVED_STATUSES = [
    StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
    StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION,
    StaffRegistrationStatus.PENDING_ADMIN_APPROVAL,
    StaffRegistrationStatus.APPROVED,
]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _hash_otp(otp: str) -> str:
    salt = secrets.token_hex(16)
    digest = _sha256(f"{salt}:{otp}")
    return f"{salt}:{digest}"


def _verify_otp_hash(otp: str, stored_hash: str) -> bool:
    if ":" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split(":", 1)
    candidate = _sha256(f"{salt}:{otp}")
    return hmac.compare_digest(candidate, expected_digest)


def _generate_staff_ref(db: Session) -> str:
    date_part = _utc_now().strftime("%Y%m%d")
    for _ in range(10):
        ref = f"STF-{date_part}-{secrets.token_hex(3).upper()}"
        if not db.query(StaffRegistrationRequest.id).filter(StaffRegistrationRequest.reference_code == ref).first():
            return ref
    return f"STF-{date_part}-{secrets.token_hex(5).upper()}"


def _generate_unique_staff_username(db: Session, email: str, full_name: str) -> str:
    local_part = email.split("@", 1)[0]
    base = re.sub(r"[^a-zA-Z0-9_.-]", "", local_part).strip("._-") or "staff"
    base = base[:60].lower()
    if len(base) < 3:
        name_slug = re.sub(r"[^a-zA-Z0-9]", "", full_name).lower()[:20]
        base = f"staff_{name_slug or 'user'}"

    candidate = base
    idx = 1
    while db.query(User.id).filter(func.lower(User.username) == candidate.lower()).first():
        candidate = f"{base[:50]}_{idx}"
        idx += 1
    return candidate


def _store_has_active_manager(db: Session, store_id: int) -> bool:
    count = (
        db.query(func.count(User.id))
        .join(StoreMembership, StoreMembership.user_id == User.id)
        .filter(
            StoreMembership.store_id == store_id,
            StoreMembership.is_active == True,
            User.role == UserRole.MANAGER,
            User.is_active == True,
        )
        .scalar()
        or 0
    )
    return int(count) > 0


def _build_status_url(raw_status_token: str) -> str:
    base_url = settings.FRONTEND_BASE_URL.rstrip("/")
    return f"{base_url}/staff/application-status?token={raw_status_token}"


def _issue_email_verification(
    db: Session,
    reg: StaffRegistrationRequest,
    client_ip: Optional[str] = None,
) -> Tuple[str, str]:
    now = _utc_now()
    # Invalidate any previously issued unused verification codes/links
    prior = (
        db.query(StaffEmailVerification)
        .filter(
            StaffEmailVerification.registration_request_id == reg.id,
            StaffEmailVerification.is_used == False,
        )
        .all()
    )
    for row in prior:
        row.is_used = True
        row.invalidated_at = now

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    raw_link_token = secrets.token_urlsafe(32)
    verif = StaffEmailVerification(
        registration_request_id=reg.id,
        email=reg.email,
        otp_hash=_hash_otp(otp_code),
        token_hash=_sha256(raw_link_token),
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        attempts=0,
        max_attempts=5,
        is_used=False,
        requested_ip=client_ip,
    )
    db.add(verif)
    db.flush()

    base_url = settings.FRONTEND_BASE_URL.rstrip("/")
    verification_url = f"{base_url}/staff/verify-email?token={raw_link_token}"
    return otp_code, verification_url


class StaffRegistrationService:
    @staticmethod
    def list_public_stores(db: Session) -> List[Store]:
        return (
            db.query(Store)
            .filter(Store.is_active == True)
            .order_by(Store.name.asc())
            .all()
        )

    @staticmethod
    def submit_registration(
        db: Session,
        req: StaffRegistrationCreate,
        client_ip: Optional[str] = None,
    ) -> Dict[str, Any]:
        if req.website and req.website.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid registration submission.",
            )

        clean_email = req.email.strip().lower()
        clean_emp_id = req.employee_id.strip() if req.employee_id else None

        store = db.query(Store).filter(Store.id == req.requested_store_id, Store.is_active == True).first()
        if not store:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The selected store does not exist or is currently inactive.",
            )

        # Robust duplicate detection (without leaking other accounts' details)
        existing_user = db.query(User.id).filter(func.lower(User.email) == clean_email).first()
        existing_request = (
            db.query(StaffRegistrationRequest.id)
            .filter(
                func.lower(StaffRegistrationRequest.email) == clean_email,
                StaffRegistrationRequest.status.in_(OPEN_OR_APPROVED_STATUSES),
            )
            .first()
        )
        if existing_user or existing_request:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "An account or active registration application for this email already exists. "
                    "Use the Application Status recovery tool to view your existing request."
                ),
            )

        if clean_emp_id:
            dup_emp_req = (
                db.query(StaffRegistrationRequest.id)
                .filter(
                    StaffRegistrationRequest.requested_store_id == store.id,
                    func.lower(StaffRegistrationRequest.employee_id) == clean_emp_id.lower(),
                    StaffRegistrationRequest.status.in_(OPEN_OR_APPROVED_STATUSES),
                )
                .first()
            )
            dup_emp_user = (
                db.query(User.id)
                .join(StoreMembership, StoreMembership.user_id == User.id)
                .filter(
                    StoreMembership.store_id == store.id,
                    StoreMembership.is_active == True,
                    func.lower(User.employee_code) == clean_emp_id.lower(),
                )
                .first()
            )
            if dup_emp_req or dup_emp_user:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An employee record or pending application with this Employee ID already exists at the selected store.",
                )

        raw_status_token = secrets.token_urlsafe(32)
        ref_code = _generate_staff_ref(db)
        reg = StaffRegistrationRequest(
            reference_code=ref_code,
            full_name=req.full_name,
            email=clean_email,
            phone=req.phone,
            age=req.age,
            employee_id=clean_emp_id,
            additional_info=req.additional_info.strip() if req.additional_info else None,
            requested_store_id=store.id,
            status=StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
            email_verified=False,
            status_token_hash=_sha256(raw_status_token),
        )
        try:
            db.add(reg)
            db.flush()

            otp_code, verification_url = _issue_email_verification(db, reg, client_ip=client_ip)
            db.add(
                AuditLog(
                    store_id=store.id,
                    user_id=None,
                    actor_role="applicant",
                    action="STAFF_APPLICATION_SUBMITTED",
                    entity_type="StaffRegistrationRequest",
                    entity_id=str(reg.id),
                    details={
                        "reference_code": ref_code,
                        "requested_store_id": store.id,
                        "store_code": store.code,
                    },
                    ip_address=client_ip,
                )
            )
            db.commit()
            db.refresh(reg)
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "An active registration application for this email already exists. "
                    "Use the Application Status recovery tool to check your status."
                ),
            )

        delivery = EmailService.send_staff_verification_email(
            to_email=reg.email,
            full_name=reg.full_name,
            store_name=store.name,
            otp_code=otp_code,
            verification_url=verification_url,
            expiry_minutes=OTP_EXPIRY_MINUTES,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=reg.email,
            email_type="STAFF_EMAIL_VERIFICATION",
            subject="Verify your StockSense Staff Registration",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "reference_code": reg.reference_code,
            "status": reg.status,
            "requested_store_name": store.name,
            "status_token": raw_status_token,
            "message": "Registration saved. Please verify your email address using the 6-digit OTP or secure link sent to your inbox.",
            "email_delivery": {
                "sent": delivery.get("sent", False),
                "configured": delivery.get("configured", False),
                "detail": delivery.get("detail"),
            },
            "submitted_at": reg.created_at,
        }

    @staticmethod
    def verify_email(
        db: Session,
        email: Optional[str],
        otp: Optional[str],
        token: Optional[str],
        client_ip: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = _utc_now()
        reg: Optional[StaffRegistrationRequest] = None
        verif: Optional[StaffEmailVerification] = None

        if token:
            token_hash = _sha256(token.strip())
            verif = db.query(StaffEmailVerification).filter(StaffEmailVerification.token_hash == token_hash).first()
            if not verif:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification link.")
            reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == verif.registration_request_id).first()
        elif email and otp:
            clean_email = email.strip().lower()
            reg = (
                db.query(StaffRegistrationRequest)
                .filter(
                    func.lower(StaffRegistrationRequest.email) == clean_email,
                    StaffRegistrationRequest.status == StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
                )
                .order_by(StaffRegistrationRequest.id.desc())
                .first()
            )
            if reg:
                verif = (
                    db.query(StaffEmailVerification)
                    .filter(
                        StaffEmailVerification.registration_request_id == reg.id,
                        StaffEmailVerification.is_used == False,
                    )
                    .order_by(StaffEmailVerification.id.desc())
                    .first()
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either a verification token link or both email and 6-digit OTP.",
            )

        if not reg or not verif:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code.")

        if verif.is_used or verif.invalidated_at is not None or verif.verified_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This verification code has already been used or superseded.")

        if _ensure_aware(verif.expires_at) <= now:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This verification code has expired. Request a new code.")

        if verif.attempts >= verif.max_attempts:
            verif.is_used = True
            verif.invalidated_at = now
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum verification attempts exceeded. Please request a new verification code.",
            )

        if otp and not token:
            if not _verify_otp_hash(otp.strip(), verif.otp_hash):
                verif.attempts += 1
                if verif.attempts >= verif.max_attempts:
                    verif.is_used = True
                    verif.invalidated_at = now
                db.commit()
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification code.")

        verif.is_used = True
        verif.verified_at = now
        reg.email_verified = True
        reg.email_verified_at = now
        reg.status = StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION

        # Rotate status token so verified applicant receives a valid private tracking token
        raw_status_token = secrets.token_urlsafe(32)
        reg.status_token_hash = _sha256(raw_status_token)

        db.add(
            AuditLog(
                store_id=reg.requested_store_id,
                user_id=None,
                actor_role="applicant",
                action="STAFF_EMAIL_VERIFIED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code},
                ip_address=client_ip,
            )
        )
        db.commit()
        db.refresh(reg)

        store = db.query(Store).filter(Store.id == reg.requested_store_id).first()
        delivery = EmailService.send_staff_manager_result_email(
            to_email=reg.email,
            full_name=reg.full_name,
            store_name=store.name if store else "Requested Store",
            reference_code=reg.reference_code,
            outcome="UNDER_REVIEW",
            status_url=_build_status_url(raw_status_token),
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=reg.email,
            email_type="STAFF_MANAGER_RESULT",
            subject=f"Staff Registration Under Review — {store.name if store else 'StockSense'} ({reg.reference_code})",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "verified": True,
            "reference_code": reg.reference_code,
            "status": reg.status,
            "status_token": raw_status_token,
            "message": "Email verified successfully. Your application is now queued for Store Manager verification.",
        }

    @staticmethod
    def resend_verification(
        db: Session,
        email: str,
        client_ip: Optional[str] = None,
        admin_actor: Optional[User] = None,
    ) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        reg = (
            db.query(StaffRegistrationRequest)
            .filter(
                func.lower(StaffRegistrationRequest.email) == clean_email,
                StaffRegistrationRequest.status == StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
            )
            .order_by(StaffRegistrationRequest.id.desc())
            .first()
        )
        if not reg:
            # Generic response prevents email enumeration for public callers
            if not admin_actor:
                return {
                    "message": "If an unverified pending registration exists for this email, a fresh verification message has been sent.",
                    "email_delivery": None,
                }
            raise HTTPException(status_code=400, detail="Application is not awaiting email verification.")

        now = _utc_now()
        if not admin_actor:
            latest_verif = (
                db.query(StaffEmailVerification)
                .filter(StaffEmailVerification.registration_request_id == reg.id)
                .order_by(StaffEmailVerification.id.desc())
                .first()
            )
            if latest_verif and (_utc_now() - _ensure_aware(latest_verif.created_at)).total_seconds() < OTP_RESEND_COOLDOWN_SECONDS:
                remaining = int(OTP_RESEND_COOLDOWN_SECONDS - (_utc_now() - _ensure_aware(latest_verif.created_at)).total_seconds())
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {max(1, remaining)} seconds before requesting another verification code.",
                )

        otp_code, verification_url = _issue_email_verification(db, reg, client_ip=client_ip)
        db.add(
            AuditLog(
                store_id=reg.requested_store_id,
                user_id=admin_actor.id if admin_actor else None,
                actor_role=admin_actor.role.value if admin_actor else "applicant",
                action="STAFF_VERIFICATION_RESENT",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code},
                ip_address=client_ip,
            )
        )
        db.commit()

        store = db.query(Store).filter(Store.id == reg.requested_store_id).first()
        delivery = EmailService.send_staff_verification_email(
            to_email=reg.email,
            full_name=reg.full_name,
            store_name=store.name if store else "Requested Store",
            otp_code=otp_code,
            verification_url=verification_url,
            expiry_minutes=OTP_EXPIRY_MINUTES,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=reg.email,
            email_type="STAFF_EMAIL_VERIFICATION",
            subject="Verify your StockSense Staff Registration",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
            triggered_by_user_id=admin_actor.id if admin_actor else None,
        )
        db.commit()

        if admin_actor:
            return {
                "message": f"Fresh verification email processed for {reg.reference_code}.",
                "email_delivery": delivery,
            }
        return {
            "message": "If an unverified pending registration exists for this email, a fresh verification message has been sent.",
            "email_delivery": {"sent": delivery.get("sent", False), "configured": delivery.get("configured", False)},
        }

    @staticmethod
    def recover_status_link(db: Session, email: str) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        reg = (
            db.query(StaffRegistrationRequest)
            .filter(func.lower(StaffRegistrationRequest.email) == clean_email)
            .order_by(StaffRegistrationRequest.id.desc())
            .first()
        )
        if reg and not reg.anonymized_at:
            raw_token = secrets.token_urlsafe(32)
            reg.status_token_hash = _sha256(raw_token)
            db.commit()
            store = db.query(Store).filter(Store.id == (reg.final_store_id or reg.requested_store_id)).first()
            delivery = EmailService.send_staff_status_recovery_email(
                to_email=reg.email,
                full_name=reg.full_name,
                reference_code=reg.reference_code,
                store_name=store.name if store else "StockSense Store",
                status_url=_build_status_url(raw_token),
            )
            EmailService.record_delivery(
                db=db,
                recipient_email=reg.email,
                email_type="STAFF_STATUS_RECOVERY",
                subject=f"StockSense Application Status Link ({reg.reference_code})",
                delivery_result=delivery,
                related_entity_type="StaffRegistrationRequest",
                related_entity_id=str(reg.id),
            )
            db.commit()
        return {
            "message": "If a registration exists for that email address, a private status tracking link has been sent to it."
        }

    @staticmethod
    def get_application_status(db: Session, status_token: str) -> Dict[str, Any]:
        token_hash = _sha256(status_token.strip())
        reg = (
            db.query(StaffRegistrationRequest)
            .filter(StaffRegistrationRequest.status_token_hash == token_hash)
            .first()
        )
        if not reg:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired status tracking token.")

        req_store = db.query(Store).filter(Store.id == reg.requested_store_id).first()
        final_store = db.query(Store).filter(Store.id == reg.final_store_id).first() if reg.final_store_id else None

        is_rejected = reg.status == StaffRegistrationStatus.REJECTED
        is_expired = reg.status == StaffRegistrationStatus.EXPIRED
        is_approved = reg.status == StaffRegistrationStatus.APPROVED

        manager_done = reg.manager_verified_at is not None or is_approved or (reg.status == StaffRegistrationStatus.PENDING_ADMIN_APPROVAL)
        manager_rejected = is_rejected and reg.manager_decision == "REJECTED"
        admin_rejected = is_rejected and reg.manager_decision != "REJECTED"

        timeline = [
            {
                "key": "submitted",
                "label": "Registration Submitted",
                "completed": True,
                "active": False,
                "failed": False,
                "timestamp": reg.created_at,
                "detail": f"Reference {reg.reference_code}",
            },
            {
                "key": "email_verification",
                "label": "Email Verification",
                "completed": reg.email_verified,
                "active": reg.status == StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
                "failed": is_expired and not reg.email_verified,
                "timestamp": reg.email_verified_at,
                "detail": "Email verified" if reg.email_verified else "Waiting for OTP or verification link",
            },
            {
                "key": "manager_verification",
                "label": "Store Manager Verification",
                "completed": manager_done and not manager_rejected,
                "active": reg.status == StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION,
                "failed": manager_rejected,
                "timestamp": reg.manager_verified_at,
                "detail": (
                    "Store association rejected"
                    if manager_rejected
                    else ("Overridden by Platform Admin" if reg.admin_override_manager else ("Verified by Store Manager" if manager_done else "Awaiting store verification"))
                ),
            },
            {
                "key": "admin_review",
                "label": "Platform Admin Review",
                "completed": is_approved or admin_rejected,
                "active": reg.status == StaffRegistrationStatus.PENDING_ADMIN_APPROVAL,
                "failed": admin_rejected,
                "timestamp": reg.admin_reviewed_at,
                "detail": "Reviewed by Platform Admin" if reg.admin_reviewed_at else "Pending Platform Admin review",
            },
            {
                "key": "decision",
                "label": "Approval or Rejection",
                "completed": is_approved or is_rejected or is_expired,
                "active": False,
                "failed": is_rejected or is_expired,
                "timestamp": reg.admin_reviewed_at or reg.manager_verified_at,
                "detail": reg.status.value.replace("_", " "),
            },
            {
                "key": "invitation",
                "label": "Activation Invitation Sent",
                "completed": reg.invitation_sent_at is not None,
                "active": is_approved and reg.invitation_sent_at is None,
                "failed": False,
                "timestamp": reg.invitation_sent_at,
                "detail": "Single-use password setup link issued" if reg.invitation_sent_at else "Issued after Platform Admin approval",
            },
            {
                "key": "activated",
                "label": "Account Activated",
                "completed": reg.activated_at is not None,
                "active": is_approved and reg.activated_at is None,
                "failed": False,
                "timestamp": reg.activated_at,
                "detail": "Ready for Staff Portal login" if reg.activated_at else "Complete password setup using your activation link",
            },
        ]

        next_action_map = {
            StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION: "Verify your email address using the 6-digit OTP or verification link sent to your inbox.",
            StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION: "Wait for your requested Store Manager to confirm your store association.",
            StaffRegistrationStatus.PENDING_ADMIN_APPROVAL: "Wait for final Platform Admin approval.",
            StaffRegistrationStatus.APPROVED: (
                "Your Staff account is active. You may sign in at /staff/login."
                if reg.activated_at
                else "Check your email for the single-use account activation link to set your password."
            ),
            StaffRegistrationStatus.REJECTED: "Your application was not approved. Review the rejection reason or contact store administration.",
            StaffRegistrationStatus.EXPIRED: "Your application expired. Submit a fresh Staff registration if needed.",
        }

        return {
            "reference_code": reg.reference_code,
            "status": reg.status,
            "requested_store_name": req_store.name if req_store else "Store",
            "assigned_store_name": final_store.name if final_store else None,
            "email_verified": reg.email_verified,
            "submitted_at": reg.created_at,
            "current_stage": next((s["label"] for s in timeline if s["active"]), reg.status.value.replace("_", " ").title()),
            "rejection_reason": reg.rejection_reason,
            "next_required_action": next_action_map.get(reg.status, ""),
            "timeline": timeline,
        }

    # =========================================================================
    # MANAGER VERIFICATION WORKFLOW
    # =========================================================================
    @staticmethod
    def list_manager_requests(
        db: Session,
        store: Store,
        status_filter: Optional[StaffRegistrationStatus] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = db.query(StaffRegistrationRequest).filter(
            StaffRegistrationRequest.requested_store_id == store.id,
            StaffRegistrationRequest.email_verified == True,
            StaffRegistrationRequest.status != StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
        )
        if status_filter:
            query = query.filter(StaffRegistrationRequest.status == status_filter)
        if search and search.strip():
            s = f"%{search.strip()}%"
            query = query.filter(
                (StaffRegistrationRequest.full_name.ilike(s))
                | (StaffRegistrationRequest.email.ilike(s))
                | (StaffRegistrationRequest.phone.ilike(s))
                | (StaffRegistrationRequest.employee_id.ilike(s))
                | (StaffRegistrationRequest.reference_code.ilike(s))
            )
        rows = query.order_by(StaffRegistrationRequest.id.desc()).all()
        return [
            {
                "id": r.id,
                "reference_code": r.reference_code,
                "full_name": r.full_name,
                "email": r.email,
                "phone": r.phone,
                "employee_id": r.employee_id,
                "additional_info": r.additional_info,
                "requested_store_id": r.requested_store_id,
                "requested_store_name": store.name,
                "status": r.status,
                "email_verified": r.email_verified,
                "email_verified_at": r.email_verified_at,
                "manager_decision": r.manager_decision,
                "manager_verified_at": r.manager_verified_at,
                "manager_notes": r.manager_notes,
                "rejection_reason": r.rejection_reason,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
            for r in rows
        ]

    @staticmethod
    def manager_verify_request(
        db: Session,
        manager: User,
        store: Store,
        request_id: int,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        if reg.requested_store_id != store.id:
            raise HTTPException(status_code=403, detail="You can only verify Staff requests for your own assigned store.")
        if not reg.email_verified or reg.status == StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION:
            raise HTTPException(status_code=400, detail="Applicant must verify their email before Manager verification.")
        if reg.status != StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION:
            raise HTTPException(status_code=400, detail=f"Cannot verify request in status '{reg.status.value}'.")

        now = _utc_now()
        reg.manager_verified_by_user_id = manager.id
        reg.manager_verified_at = now
        reg.manager_decision = "APPROVED"
        reg.manager_notes = notes.strip() if notes else None
        reg.status = StaffRegistrationStatus.PENDING_ADMIN_APPROVAL

        db.add(
            AuditLog(
                store_id=store.id,
                user_id=manager.id,
                actor_role=manager.role.value,
                action="STAFF_MANAGER_VERIFIED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code, "store_id": store.id},
            )
        )
        db.commit()
        db.refresh(reg)

        delivery = EmailService.send_staff_manager_result_email(
            to_email=reg.email,
            full_name=reg.full_name,
            store_name=store.name,
            reference_code=reg.reference_code,
            outcome="VERIFIED",
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=reg.email,
            email_type="STAFF_MANAGER_RESULT",
            subject=f"Store Verification Completed — {store.name} ({reg.reference_code})",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
            triggered_by_user_id=manager.id,
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "id": reg.id,
            "reference_code": reg.reference_code,
            "full_name": reg.full_name,
            "email": reg.email,
            "phone": reg.phone,
            "employee_id": reg.employee_id,
            "additional_info": reg.additional_info,
            "requested_store_id": reg.requested_store_id,
            "requested_store_name": store.name,
            "status": reg.status,
            "email_verified": reg.email_verified,
            "email_verified_at": reg.email_verified_at,
            "manager_decision": reg.manager_decision,
            "manager_verified_at": reg.manager_verified_at,
            "manager_notes": reg.manager_notes,
            "rejection_reason": reg.rejection_reason,
            "created_at": reg.created_at,
            "updated_at": reg.updated_at,
        }

    @staticmethod
    def manager_reject_request(
        db: Session,
        manager: User,
        store: Store,
        request_id: int,
        reason: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        if reg.requested_store_id != store.id:
            raise HTTPException(status_code=403, detail="You can only reject Staff requests for your own assigned store.")
        if not reg.email_verified or reg.status == StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION:
            raise HTTPException(status_code=400, detail="Unverified requests cannot enter Manager review.")
        if reg.status != StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION:
            raise HTTPException(status_code=400, detail=f"Cannot reject request in status '{reg.status.value}'.")

        now = _utc_now()
        reg.manager_verified_by_user_id = manager.id
        reg.manager_verified_at = now
        reg.manager_decision = "REJECTED"
        reg.manager_notes = notes.strip() if notes else None
        reg.rejection_reason = reason.strip()
        reg.status = StaffRegistrationStatus.REJECTED
        reg.retention_expires_at = now + timedelta(days=RETENTION_DAYS)

        db.add(
            AuditLog(
                store_id=store.id,
                user_id=manager.id,
                actor_role=manager.role.value,
                action="STAFF_MANAGER_REJECTED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code, "store_id": store.id, "reason": reg.rejection_reason},
            )
        )
        db.commit()
        db.refresh(reg)

        delivery = EmailService.send_staff_manager_result_email(
            to_email=reg.email,
            full_name=reg.full_name,
            store_name=store.name,
            reference_code=reg.reference_code,
            outcome="REJECTED",
            reason=reg.rejection_reason,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=reg.email,
            email_type="STAFF_MANAGER_RESULT",
            subject=f"Staff Registration Update — {store.name} ({reg.reference_code})",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
            triggered_by_user_id=manager.id,
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "id": reg.id,
            "reference_code": reg.reference_code,
            "full_name": reg.full_name,
            "email": reg.email,
            "phone": reg.phone,
            "employee_id": reg.employee_id,
            "additional_info": reg.additional_info,
            "requested_store_id": reg.requested_store_id,
            "requested_store_name": store.name,
            "status": reg.status,
            "email_verified": reg.email_verified,
            "email_verified_at": reg.email_verified_at,
            "manager_decision": reg.manager_decision,
            "manager_verified_at": reg.manager_verified_at,
            "manager_notes": reg.manager_notes,
            "rejection_reason": reg.rejection_reason,
            "created_at": reg.created_at,
            "updated_at": reg.updated_at,
        }

    # =========================================================================
    # PLATFORM ADMIN STAFF REQUEST MANAGEMENT & APPROVAL
    # =========================================================================
    @staticmethod
    def serialize_platform_items_batch(db: Session, regs: List[StaffRegistrationRequest]) -> List[Dict[str, Any]]:
        if not regs:
            return []

        store_ids = {r.requested_store_id for r in regs} | {r.final_store_id for r in regs if r.final_store_id}
        user_ids = (
            {r.manager_verified_by_user_id for r in regs if r.manager_verified_by_user_id}
            | {r.admin_reviewed_by_user_id for r in regs if r.admin_reviewed_by_user_id}
            | {r.approved_user_id for r in regs if r.approved_user_id}
        )
        reg_id_strs = [str(r.id) for r in regs]

        stores_map = {s.id: s for s in db.query(Store).filter(Store.id.in_(store_ids)).all()} if store_ids else {}
        users_map = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}
        active_mgr_stores = set(
            row[0]
            for row in db.query(StoreMembership.store_id)
            .join(User, StoreMembership.user_id == User.id)
            .filter(
                StoreMembership.store_id.in_(store_ids),
                StoreMembership.is_active == True,
                User.role == UserRole.MANAGER,
                User.is_active == True,
            )
            .distinct()
            .all()
        ) if store_ids else set()

        latest_email_by_id: Dict[str, EmailDeliveryLog] = {}
        if reg_id_strs:
            email_rows = (
                db.query(EmailDeliveryLog)
                .filter(
                    EmailDeliveryLog.related_entity_type == "StaffRegistrationRequest",
                    EmailDeliveryLog.related_entity_id.in_(reg_id_strs),
                )
                .order_by(EmailDeliveryLog.id.desc())
                .all()
            )
            for e in email_rows:
                if e.related_entity_id not in latest_email_by_id:
                    latest_email_by_id[e.related_entity_id] = e

        results = []
        for reg in regs:
            req_store = stores_map.get(reg.requested_store_id)
            final_store = stores_map.get(reg.final_store_id) if reg.final_store_id else None
            mgr = users_map.get(reg.manager_verified_by_user_id) if reg.manager_verified_by_user_id else None
            adm = users_map.get(reg.admin_reviewed_by_user_id) if reg.admin_reviewed_by_user_id else None
            approved_user = users_map.get(reg.approved_user_id) if reg.approved_user_id else None
            latest_email = latest_email_by_id.get(str(reg.id))
            results.append({
                "id": reg.id,
                "reference_code": reg.reference_code,
                "full_name": reg.full_name,
                "email": reg.email,
                "phone": reg.phone,
                "employee_id": reg.employee_id,
                "additional_info": reg.additional_info,
                "requested_store_id": reg.requested_store_id,
                "requested_store_name": req_store.name if req_store else "Store",
                "requested_store_code": req_store.code if req_store else "",
                "final_store_id": reg.final_store_id,
                "final_store_name": final_store.name if final_store else None,
                "final_store_code": final_store.code if final_store else None,
                "status": reg.status,
                "email_verified": reg.email_verified,
                "email_verified_at": reg.email_verified_at,
                "manager_decision": reg.manager_decision,
                "manager_verified_by_name": mgr.full_name if mgr else None,
                "manager_verified_at": reg.manager_verified_at,
                "manager_notes": reg.manager_notes,
                "admin_reviewed_by_name": adm.full_name if adm else None,
                "admin_reviewed_at": reg.admin_reviewed_at,
                "admin_override_manager": reg.admin_override_manager,
                "admin_notes": reg.admin_notes,
                "rejection_reason": reg.rejection_reason,
                "approved_user_id": reg.approved_user_id,
                "approved_user_active": approved_user.is_active if approved_user else None,
                "requires_password_setup": approved_user.requires_password_setup if approved_user else None,
                "invitation_sent_at": reg.invitation_sent_at,
                "activated_at": reg.activated_at,
                "store_has_active_manager": reg.requested_store_id in active_mgr_stores,
                "latest_email_status": latest_email.status if latest_email else None,
                "latest_email_error": latest_email.error_reason if latest_email else None,
                "created_at": reg.created_at,
                "updated_at": reg.updated_at,
            })
        return results

    @staticmethod
    def serialize_platform_item(db: Session, reg: StaffRegistrationRequest) -> Dict[str, Any]:
        return StaffRegistrationService.serialize_platform_items_batch(db, [reg])[0]

    @staticmethod
    def get_platform_summary(db: Session) -> Dict[str, int]:
        counts = dict(
            db.query(StaffRegistrationRequest.status, func.count(StaffRegistrationRequest.id))
            .group_by(StaffRegistrationRequest.status)
            .all()
        )
        total = sum(int(v or 0) for v in counts.values())
        return {
            "total": total,
            "pending_email_verification": int(counts.get(StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION, 0)),
            "pending_manager_verification": int(counts.get(StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION, 0)),
            "pending_admin_approval": int(counts.get(StaffRegistrationStatus.PENDING_ADMIN_APPROVAL, 0)),
            "approved": int(counts.get(StaffRegistrationStatus.APPROVED, 0)),
            "rejected": int(counts.get(StaffRegistrationStatus.REJECTED, 0)),
            "expired": int(counts.get(StaffRegistrationStatus.EXPIRED, 0)),
        }

    @staticmethod
    def list_platform_requests(
        db: Session,
        status_filter: Optional[StaffRegistrationStatus] = None,
        store_id: Optional[int] = None,
        search: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 25,
    ) -> Dict[str, Any]:
        query = db.query(StaffRegistrationRequest)
        if status_filter:
            query = query.filter(StaffRegistrationRequest.status == status_filter)
        if store_id:
            query = query.filter(
                (StaffRegistrationRequest.requested_store_id == store_id)
                | (StaffRegistrationRequest.final_store_id == store_id)
            )
        if search and search.strip():
            s = f"%{search.strip()}%"
            query = query.filter(
                (StaffRegistrationRequest.full_name.ilike(s))
                | (StaffRegistrationRequest.email.ilike(s))
                | (StaffRegistrationRequest.phone.ilike(s))
                | (StaffRegistrationRequest.employee_id.ilike(s))
                | (StaffRegistrationRequest.reference_code.ilike(s))
            )
        if date_from:
            try:
                start_dt = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)
                query = query.filter(StaffRegistrationRequest.created_at >= start_dt)
            except ValueError:
                pass
        if date_to:
            try:
                end_dt = datetime.fromisoformat(date_to).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
                query = query.filter(StaffRegistrationRequest.created_at <= end_dt)
            except ValueError:
                pass

        total = int(query.count())
        order_col = StaffRegistrationRequest.id.asc() if sort == "oldest" else StaffRegistrationRequest.id.desc()
        rows = query.order_by(order_col).offset((page - 1) * page_size).limit(page_size).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": StaffRegistrationService.serialize_platform_items_batch(db, rows),
        }

    @staticmethod
    def get_platform_request_detail(db: Session, request_id: int) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        base = StaffRegistrationService.serialize_platform_item(db, reg)

        logs = (
            db.query(AuditLog)
            .filter(
                AuditLog.entity_type == "StaffRegistrationRequest",
                AuditLog.entity_id == str(reg.id),
            )
            .order_by(AuditLog.id.desc())
            .all()
        )
        actor_ids = {l.user_id for l in logs if l.user_id}
        if reg.approved_user_id:
            user_logs = (
                db.query(AuditLog)
                .filter(
                    AuditLog.entity_type == "User",
                    AuditLog.entity_id == str(reg.approved_user_id),
                )
                .order_by(AuditLog.id.desc())
                .all()
            )
            logs = sorted(logs + user_logs, key=lambda x: x.id, reverse=True)
            actor_ids.update(l.user_id for l in user_logs if l.user_id)

        actors_map = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()} if actor_ids else {}
        email_logs = (
            db.query(EmailDeliveryLog)
            .filter(
                EmailDeliveryLog.related_entity_type == "StaffRegistrationRequest",
                EmailDeliveryLog.related_entity_id == str(reg.id),
            )
            .order_by(EmailDeliveryLog.id.desc())
            .all()
        )
        pending_inv = None
        if reg.approved_user_id:
            pending_inv = (
                db.query(AccountInvitation)
                .filter(
                    AccountInvitation.user_id == reg.approved_user_id,
                    AccountInvitation.consumed_at.is_(None),
                )
                .order_by(AccountInvitation.id.desc())
                .first()
            )

        base.update({
            "age": reg.age,
            "anonymized_at": reg.anonymized_at,
            "retention_expires_at": reg.retention_expires_at,
            "pending_invitation_expires_at": pending_inv.expires_at if pending_inv else None,
            "audit_history": [
                {
                    "id": l.id,
                    "action": l.action,
                    "actor_name": actors_map.get(l.user_id, l.actor_role or "System"),
                    "actor_role": l.actor_role,
                    "details": l.details,
                    "created_at": l.created_at,
                }
                for l in logs
            ],
            "email_deliveries": [
                {
                    "id": e.id,
                    "email_type": e.email_type,
                    "recipient_email": e.recipient_email,
                    "subject": e.subject,
                    "status": e.status.value,
                    "attempts": e.attempts,
                    "last_attempt_at": e.last_attempt_at,
                    "delivered_at": e.delivered_at,
                    "error_reason": e.error_reason,
                }
                for e in email_logs
            ],
        })
        return base

    @staticmethod
    def approve_request(
        db: Session,
        platform_admin: User,
        request_id: int,
        final_store_id: Optional[int] = None,
        admin_notes: Optional[str] = None,
        override_manager: bool = False,
    ) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        if not reg.email_verified or reg.status == StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION:
            raise HTTPException(status_code=400, detail="Cannot approve an unverified email registration.")
        if reg.status in {StaffRegistrationStatus.APPROVED, StaffRegistrationStatus.REJECTED, StaffRegistrationStatus.EXPIRED}:
            raise HTTPException(status_code=400, detail=f"Request is already finalized ({reg.status.value}).")

        if reg.status == StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION:
            if not override_manager or not (admin_notes and admin_notes.strip()):
                raise HTTPException(
                    status_code=400,
                    detail="Store Manager verification is pending. Either wait for Manager review or supply override_manager=true with documented admin_notes.",
                )

        target_store_id = final_store_id or reg.requested_store_id
        target_store = db.query(Store).filter(Store.id == target_store_id, Store.is_active == True).first()
        if not target_store:
            raise HTTPException(status_code=400, detail="Target store does not exist or is inactive.")

        if db.query(User.id).filter(func.lower(User.email) == reg.email.lower()).first():
            raise HTTPException(status_code=409, detail="A user account with this email already exists.")

        now = _utc_now()
        username = _generate_unique_staff_username(db, reg.email, reg.full_name)
        staff_user = User(
            email=reg.email.lower(),
            username=username,
            hashed_password=get_password_hash(secrets.token_urlsafe(32)),
            full_name=reg.full_name,
            phone=reg.phone,
            employee_code=reg.employee_id,
            role=UserRole.STAFF,
            is_active=False,
            is_superuser=False,
            requires_password_setup=True,
            token_version=0,
        )
        db.add(staff_user)
        db.flush()

        db.add(
            StoreMembership(
                user_id=staff_user.id,
                store_id=target_store.id,
                role=UserRole.STAFF,
                is_default=True,
                is_active=True,
                started_at=now,
            )
        )

        invitation, activation_url = OnboardingService.create_invitation(
            db=db,
            user=staff_user,
            store_id=target_store.id,
            staff_request_id=reg.id,
            created_by_user_id=platform_admin.id,
            ttl_hours=48,
        )

        reg.final_store_id = target_store.id
        reg.status = StaffRegistrationStatus.APPROVED
        reg.admin_reviewed_by_user_id = platform_admin.id
        reg.admin_reviewed_at = now
        reg.admin_override_manager = bool(override_manager and reg.manager_verified_at is None)
        reg.admin_notes = admin_notes.strip() if admin_notes else None
        reg.approved_user_id = staff_user.id
        reg.invitation_sent_at = now

        if target_store.id != reg.requested_store_id:
            db.add(
                AuditLog(
                    store_id=target_store.id,
                    user_id=platform_admin.id,
                    actor_role=platform_admin.role.value,
                    action="STAFF_STORE_ASSIGNMENT_CHANGED",
                    entity_type="StaffRegistrationRequest",
                    entity_id=str(reg.id),
                    details={
                        "reference_code": reg.reference_code,
                        "from_store_id": reg.requested_store_id,
                        "to_store_id": target_store.id,
                    },
                )
            )

        db.add(
            AuditLog(
                store_id=target_store.id,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_ACCOUNT_CREATED",
                entity_type="User",
                entity_id=str(staff_user.id),
                details={"username": staff_user.username, "role": "staff", "store_id": target_store.id},
            )
        )
        db.add(
            AuditLog(
                store_id=target_store.id,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_APPLICATION_APPROVED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={
                    "reference_code": reg.reference_code,
                    "approved_user_id": staff_user.id,
                    "store_code": target_store.code,
                    "override_manager": reg.admin_override_manager,
                },
            )
        )
        # Commit account & approval transactionally before external SMTP call
        db.commit()
        db.refresh(reg)

        delivery = EmailService.send_staff_approval_invitation_email(
            to_email=staff_user.email,
            full_name=staff_user.full_name,
            store_name=target_store.name,
            store_code=target_store.code,
            reference_code=reg.reference_code,
            activation_url=activation_url,
            expiry_hours=48,
            is_reminder=False,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=staff_user.email,
            email_type="STAFF_APPROVAL_INVITATION",
            subject=f"Approved: Activate Your StockSense Staff Account — {target_store.name}",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
            triggered_by_user_id=platform_admin.id,
        )
        db.add(
            AuditLog(
                store_id=target_store.id,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_INVITATION_SENT" if delivery.get("sent") else "STAFF_INVITATION_DELIVERY_FAILED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code, "sent": delivery.get("sent", False)},
            )
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "request": StaffRegistrationService.serialize_platform_item(db, reg),
            "user_id": staff_user.id,
            "username": staff_user.username,
            "email": staff_user.email,
            "store_id": target_store.id,
            "store_name": target_store.name,
            "store_code": target_store.code,
            "invitation_expires_at": invitation.expires_at,
            "email_delivery": delivery,
            "manual_activation_url": None if delivery.get("sent") else activation_url,
        }

    @staticmethod
    def reject_request(
        db: Session,
        platform_admin: User,
        request_id: int,
        reason: str,
        admin_notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        if reg.status in {StaffRegistrationStatus.APPROVED, StaffRegistrationStatus.REJECTED, StaffRegistrationStatus.EXPIRED}:
            raise HTTPException(status_code=400, detail=f"Request is already finalized ({reg.status.value}).")

        now = _utc_now()
        reg.status = StaffRegistrationStatus.REJECTED
        reg.admin_reviewed_by_user_id = platform_admin.id
        reg.admin_reviewed_at = now
        reg.rejection_reason = reason.strip()
        if admin_notes:
            reg.admin_notes = admin_notes.strip()
        reg.retention_expires_at = now + timedelta(days=RETENTION_DAYS)

        db.add(
            AuditLog(
                store_id=reg.requested_store_id,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_APPLICATION_REJECTED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code, "reason": reg.rejection_reason},
            )
        )
        db.commit()
        db.refresh(reg)

        store = db.query(Store).filter(Store.id == reg.requested_store_id).first()
        delivery = EmailService.send_staff_rejection_email(
            to_email=reg.email,
            full_name=reg.full_name,
            store_name=store.name if store else "Requested Store",
            reference_code=reg.reference_code,
            reason=reg.rejection_reason,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=reg.email,
            email_type="STAFF_REJECTION_NOTICE",
            subject=f"StockSense Staff Registration Update ({reg.reference_code})",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
            triggered_by_user_id=platform_admin.id,
        )
        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return StaffRegistrationService.serialize_platform_item(db, reg)

    @staticmethod
    def resend_invitation(db: Session, platform_admin: User, request_id: int) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        if reg.status != StaffRegistrationStatus.APPROVED or not reg.approved_user_id:
            raise HTTPException(status_code=400, detail="Invitations can only be resent for approved Staff accounts.")

        staff_user = db.query(User).filter(User.id == reg.approved_user_id).first()
        if not staff_user:
            raise HTTPException(status_code=404, detail="Approved Staff account not found.")
        if not getattr(staff_user, "requires_password_setup", False):
            raise HTTPException(status_code=400, detail="This Staff account has already completed password activation.")

        store = db.query(Store).filter(Store.id == (reg.final_store_id or reg.requested_store_id)).first()
        invitation, activation_url = OnboardingService.create_invitation(
            db=db,
            user=staff_user,
            store_id=store.id if store else None,
            staff_request_id=reg.id,
            created_by_user_id=platform_admin.id,
            ttl_hours=48,
        )
        reg.invitation_sent_at = _utc_now()
        db.add(
            AuditLog(
                store_id=store.id if store else None,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_INVITATION_RESENT",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code, "user_id": staff_user.id},
            )
        )
        db.commit()

        delivery = EmailService.send_staff_approval_invitation_email(
            to_email=staff_user.email,
            full_name=staff_user.full_name,
            store_name=store.name if store else "StockSense Store",
            store_code=store.code if store else "",
            reference_code=reg.reference_code,
            activation_url=activation_url,
            expiry_hours=48,
            is_reminder=True,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=staff_user.email,
            email_type="INVITATION_REMINDER",
            subject=f"Reminder: Activate Your StockSense Staff Account — {store.name if store else 'StockSense'}",
            delivery_result=delivery,
            related_entity_type="StaffRegistrationRequest",
            related_entity_id=str(reg.id),
            triggered_by_user_id=platform_admin.id,
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "request": StaffRegistrationService.serialize_platform_item(db, reg),
            "invitation_expires_at": invitation.expires_at,
            "email_delivery": delivery,
            "manual_activation_url": None if delivery.get("sent") else activation_url,
        }

    @staticmethod
    def bulk_process(db: Session, platform_admin: User, req: PlatformStaffBulkRequest) -> Dict[str, Any]:
        if not req.confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit confirmation (confirm=true) is required before executing bulk operations.",
            )

        target_status = (
            StaffRegistrationStatus.REJECTED if req.action == "REJECT" else StaffRegistrationStatus.EXPIRED
        )
        reason_text = (req.reason or "").strip() or (
            "Bulk rejected by Platform Admin." if req.action == "REJECT" else "Marked expired by Platform Admin."
        )
        now = _utc_now()
        updated = 0
        skipped: List[int] = []

        for rid in req.request_ids:
            row = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == rid).first()
            if not row or row.status in {StaffRegistrationStatus.APPROVED, StaffRegistrationStatus.REJECTED, StaffRegistrationStatus.EXPIRED}:
                skipped.append(rid)
                continue

            row.status = target_status
            row.admin_reviewed_by_user_id = platform_admin.id
            row.admin_reviewed_at = now
            row.rejection_reason = reason_text if req.action == "REJECT" else row.rejection_reason
            row.retention_expires_at = now + timedelta(days=RETENTION_DAYS)

            db.add(
                AuditLog(
                    store_id=row.requested_store_id,
                    user_id=platform_admin.id,
                    actor_role=platform_admin.role.value,
                    action=f"STAFF_APPLICATION_BULK_{req.action}",
                    entity_type="StaffRegistrationRequest",
                    entity_id=str(row.id),
                    details={"reference_code": row.reference_code, "reason": reason_text},
                )
            )
            updated += 1

        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return {"updated": updated, "skipped": skipped, "action": req.action}

    @staticmethod
    def anonymize_request(db: Session, platform_admin: User, request_id: int) -> Dict[str, Any]:
        reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
        if not reg:
            raise HTTPException(status_code=404, detail="Staff registration request not found.")
        if reg.status not in {StaffRegistrationStatus.REJECTED, StaffRegistrationStatus.EXPIRED}:
            raise HTTPException(status_code=400, detail="Only rejected or expired registration requests can be anonymized.")
        if reg.anonymized_at is not None:
            return {"message": "Application PII has already been anonymized.", "anonymized_at": reg.anonymized_at}

        now = _utc_now()
        reg.full_name = "Anonymized Applicant"
        reg.email = f"redacted-{reg.id}@anonymized.invalid"
        reg.phone = "REDACTED"
        reg.age = 0
        reg.employee_id = None
        reg.additional_info = None
        reg.status_token_hash = None
        reg.anonymized_at = now

        db.add(
            AuditLog(
                store_id=reg.requested_store_id,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_APPLICATION_ANONYMIZED",
                entity_type="StaffRegistrationRequest",
                entity_id=str(reg.id),
                details={"reference_code": reg.reference_code},
            )
        )
        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return {"message": f"PII redacted for {reg.reference_code}.", "anonymized_at": now}

    @staticmethod
    def transfer_staff_store(
        db: Session,
        platform_admin: User,
        user_id: int,
        target_store_id: int,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        staff_user = db.query(User).filter(User.id == user_id, User.role != UserRole.PLATFORM_ADMIN).first()
        if not staff_user:
            raise HTTPException(status_code=404, detail="Staff user not found.")
        if staff_user.role == UserRole.MANAGER:
            OnboardingService.ensure_store_keeps_manager(db, staff_user, candidate_store_id=target_store_id)

        target_store = db.query(Store).filter(Store.id == target_store_id, Store.is_active == True).first()
        if not target_store:
            raise HTTPException(status_code=404, detail="Target store not found or inactive.")

        now = _utc_now()
        active_mems = (
            db.query(StoreMembership)
            .filter(StoreMembership.user_id == staff_user.id, StoreMembership.is_active == True)
            .all()
        )
        previous_store_ids = [m.store_id for m in active_mems]
        if previous_store_ids == [target_store.id]:
            raise HTTPException(status_code=400, detail="User is already actively assigned to the target store.")

        for mem in active_mems:
            mem.is_active = False
            mem.is_default = False
            mem.ended_at = now

        db.add(
            StoreMembership(
                user_id=staff_user.id,
                store_id=target_store.id,
                role=staff_user.role,
                is_default=True,
                is_active=True,
                started_at=now,
            )
        )
        # Rotate token_version so cached store claims/tokens require fresh login
        staff_user.token_version = getattr(staff_user, "token_version", 0) + 1

        db.add(
            AuditLog(
                store_id=target_store.id,
                user_id=platform_admin.id,
                actor_role=platform_admin.role.value,
                action="STAFF_STORE_TRANSFERRED",
                entity_type="User",
                entity_id=str(staff_user.id),
                details={
                    "username": staff_user.username,
                    "from_store_ids": previous_store_ids,
                    "to_store_id": target_store.id,
                    "to_store_code": target_store.code,
                    "reason": reason.strip() if reason else None,
                },
            )
        )
        db.commit()
        invalidate_auth_cache(staff_user.id)
        invalidate_user_enrich_cache(staff_user.id)
        backend_cache.invalidate_prefix("platform:")

        return {
            "message": f"Transferred {staff_user.full_name} to {target_store.name} ({target_store.code}). Historical records preserved.",
            "user_id": staff_user.id,
            "new_store_id": target_store.id,
            "new_store_name": target_store.name,
            "previous_store_ids": previous_store_ids,
        }

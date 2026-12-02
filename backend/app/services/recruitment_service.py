import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, update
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
    Store,
    StoreMembership,
    User,
    UserRole,
    Vacancy,
    VacancyApplication,
    VacancyApplicationStatus,
    VacancyEmploymentType,
    VacancyStatus,
)
from app.routers.auth import invalidate_user_enrich_cache
from app.schemas.recruitment import (
    VacancyApplicationCreate,
    VacancyCreate,
    VacancyUpdate,
)
from app.services.email_service import EmailService
from app.services.onboarding_service import OnboardingService

OTP_EXPIRY_MINUTES = 15
OTP_RESEND_COOLDOWN_SECONDS = 60
MAX_RESUME_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_RESUME_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt"}
RESUME_STORAGE_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "resumes"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _sha256(val: str) -> str:
    return hashlib.sha256(val.encode("utf-8")).hexdigest()


def _hash_otp(otp: str) -> str:
    salt = secrets.token_hex(16)
    return f"{salt}:{_sha256(f'{salt}:{otp}')}"


def _verify_otp_hash(otp: str, stored_hash: str) -> bool:
    if ":" not in stored_hash:
        return False
    salt, expected = stored_hash.split(":", 1)
    return hmac.compare_digest(_sha256(f"{salt}:{otp}"), expected)


def _store_has_active_manager(db: Session, store_id: int) -> bool:
    cnt = (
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
    return int(cnt) > 0


def _gen_ref(db: Session, model_cls, prefix: str) -> str:
    date_part = _utc_now().strftime("%Y%m%d")
    for _ in range(10):
        ref = f"{prefix}-{date_part}-{secrets.token_hex(3).upper()}"
        if not db.query(model_cls.id).filter(model_cls.reference_code == ref).first():
            return ref
    return f"{prefix}-{date_part}-{secrets.token_hex(5).upper()}"


def _generate_unique_username(db: Session, email: str, full_name: str) -> str:
    local_part = email.split("@", 1)[0]
    base = re.sub(r"[^a-zA-Z0-9_.-]", "", local_part).strip("._-") or "staff"
    base = base[:60].lower()
    if len(base) < 3:
        slug = re.sub(r"[^a-zA-Z0-9]", "", full_name).lower()[:20]
        base = f"staff_{slug or 'user'}"
    candidate = base
    idx = 1
    while db.query(User.id).filter(func.lower(User.username) == candidate.lower()).first():
        candidate = f"{base[:50]}_{idx}"
        idx += 1
    return candidate


def _build_status_url(raw_status_token: str) -> str:
    base = settings.FRONTEND_BASE_URL.rstrip("/")
    return f"{base}/staff/application-status?token={raw_status_token}"


def _issue_application_otp(
    db: Session,
    app_obj: VacancyApplication,
    client_ip: Optional[str] = None,
) -> Tuple[str, str]:
    now = _utc_now()
    prior = (
        db.query(StaffEmailVerification)
        .filter(
            StaffEmailVerification.vacancy_application_id == app_obj.id,
            StaffEmailVerification.is_used == False,
        )
        .all()
    )
    for row in prior:
        row.is_used = True
        row.invalidated_at = now

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    raw_link_token = secrets.token_urlsafe(32)
    db.add(
        StaffEmailVerification(
            vacancy_application_id=app_obj.id,
            email=app_obj.email,
            otp_hash=_hash_otp(otp_code),
            token_hash=_sha256(raw_link_token),
            expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
            attempts=0,
            max_attempts=5,
            is_used=False,
            requested_ip=client_ip,
        )
    )
    db.flush()
    base = settings.FRONTEND_BASE_URL.rstrip("/")
    return otp_code, f"{base}/staff/verify-email?token={raw_link_token}"


async def save_uploaded_resume(resume: Optional[UploadFile]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if not resume or not resume.filename:
        return None, None, None
    orig_name = Path(resume.filename).name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported resume file type '{ext}'. Allowed formats: PDF, DOC, DOCX, TXT.",
        )
    data = await resume.read(MAX_RESUME_BYTES + 1)
    if len(data) > MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resume file exceeds maximum allowed size of 2 MB.",
        )
    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded resume file is empty.")

    RESUME_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    storage_key = f"{uuid.uuid4().hex}{ext}"
    target_path = (RESUME_STORAGE_DIR / storage_key).resolve()
    if not str(target_path).startswith(str(RESUME_STORAGE_DIR.resolve())):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid resume storage path.")
    target_path.write_bytes(data)
    return orig_name[:240], storage_key, (resume.content_type or "application/octet-stream")[:120]


def _effective_vacancy_status(v: Vacancy, now: datetime) -> str:
    if v.status == VacancyStatus.PUBLISHED:
        if _ensure_aware(v.application_deadline) <= now:
            return "EXPIRED"
        if v.openings_filled >= v.openings_total:
            return "FULL"
    return v.status.value


class RecruitmentService:
    # =========================================================================
    # PUBLIC VACANCY DISCOVERY & APPLICATION
    # =========================================================================
    @staticmethod
    def _eligible_public_vacancies_query(db: Session, now: datetime):
        return (
            db.query(Vacancy, Store)
            .join(Store, Store.id == Vacancy.store_id)
            .filter(
                Vacancy.status == VacancyStatus.PUBLISHED,
                Vacancy.application_deadline > now,
                Vacancy.openings_filled < Vacancy.openings_total,
                Store.is_active == True,
            )
        )

    @staticmethod
    def serialize_public_vacancy(v: Vacancy, s: Store, full_detail: bool = False) -> Dict[str, Any]:
        remaining = max(0, v.openings_total - v.openings_filled)
        location = (s.address or "").strip() or "Retail Location"
        short_desc = v.job_description.strip()
        if len(short_desc) > 220:
            short_desc = short_desc[:217].rstrip() + "..."
        base = {
            "id": v.id,
            "reference_code": v.reference_code,
            "job_title": v.job_title,
            "store_id": s.id,
            "store_name": s.name,
            "store_code": s.code,
            "store_location": location,
            "employment_type": v.employment_type,
            "openings_total": v.openings_total,
            "openings_remaining": remaining,
            "required_skills": v.required_skills,
            "min_experience": v.min_experience,
            "salary_range": v.salary_range,
            "working_hours": v.working_hours,
            "application_deadline": v.application_deadline,
            "short_description": short_desc,
            "published_at": v.published_at,
            "created_at": v.created_at,
        }
        if full_detail:
            base.update({
                "job_description": v.job_description,
                "responsibilities": v.responsibilities,
                "preferred_qualifications": v.preferred_qualifications,
                "additional_requirements": v.additional_requirements,
                "min_age": v.min_age,
                "max_age": v.max_age,
            })
        return base

    @staticmethod
    def list_public_vacancies(
        db: Session,
        search: Optional[str] = None,
        location: Optional[str] = None,
        employment_type: Optional[VacancyEmploymentType] = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 12,
    ) -> Dict[str, Any]:
        now = _utc_now()
        query = RecruitmentService._eligible_public_vacancies_query(db, now)
        if search and search.strip():
            s_term = f"%{search.strip()}%"
            query = query.filter(
                (Vacancy.job_title.ilike(s_term))
                | (Vacancy.required_skills.ilike(s_term))
                | (Store.name.ilike(s_term))
            )
        if location and location.strip():
            loc_term = f"%{location.strip()}%"
            query = query.filter(Store.address.ilike(loc_term) | Store.name.ilike(loc_term))
        if employment_type is not None:
            query = query.filter(Vacancy.employment_type == employment_type)

        order_col = Vacancy.application_deadline.asc() if sort == "deadline" else Vacancy.published_at.desc().nullslast(), Vacancy.id.desc()
        if isinstance(order_col, tuple):
            rows = query.order_by(*order_col).all()
        else:
            rows = query.order_by(order_col).all()

        # Enforce authorized store manager eligibility strictly
        mgr_cache: Dict[int, bool] = {}
        eligible_items: List[Dict[str, Any]] = []
        distinct_locations = set()
        for vac, st in rows:
            if st.id not in mgr_cache:
                mgr_cache[st.id] = _store_has_active_manager(db, st.id)
            if not mgr_cache[st.id]:
                continue
            item = RecruitmentService.serialize_public_vacancy(vac, st, full_detail=False)
            eligible_items.append(item)
            if item["store_location"]:
                distinct_locations.add(item["store_location"])

        total = len(eligible_items)
        start = (page - 1) * page_size
        paged = eligible_items[start : start + page_size]
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "locations": sorted(distinct_locations),
            "items": paged,
        }

    @staticmethod
    def get_public_vacancy_detail(db: Session, vacancy_id: int) -> Dict[str, Any]:
        now = _utc_now()
        row = (
            RecruitmentService._eligible_public_vacancies_query(db, now)
            .filter(Vacancy.id == vacancy_id)
            .first()
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vacancy not found or no longer accepting applications.",
            )
        vac, store = row
        if not _store_has_active_manager(db, store.id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vacancy is not currently open for applications.",
            )
        return RecruitmentService.serialize_public_vacancy(vac, store, full_detail=True)

    @staticmethod
    def submit_vacancy_application(
        db: Session,
        vacancy_id: int,
        req: VacancyApplicationCreate,
        client_ip: Optional[str] = None,
        resume_meta: Tuple[Optional[str], Optional[str], Optional[str]] = (None, None, None),
    ) -> Dict[str, Any]:
        if req.website and req.website.strip():
            raise HTTPException(status_code=400, detail="Invalid application submission.")

        now = _utc_now()
        vac = db.query(Vacancy).filter(Vacancy.id == vacancy_id).first()
        if not vac:
            raise HTTPException(status_code=404, detail="Vacancy not found.")

        store = db.query(Store).filter(Store.id == vac.store_id, Store.is_active == True).first()
        if not store or vac.status != VacancyStatus.PUBLISHED:
            raise HTTPException(status_code=400, detail="This vacancy is not currently accepting applications.")
        if _ensure_aware(vac.application_deadline) <= now:
            raise HTTPException(status_code=400, detail="The application deadline for this vacancy has passed.")
        if vac.openings_filled >= vac.openings_total:
            raise HTTPException(status_code=400, detail="All openings for this vacancy have been filled.")
        if not _store_has_active_manager(db, store.id):
            raise HTTPException(status_code=400, detail="This store currently has no active hiring Manager.")

        if vac.min_age is not None and req.age < vac.min_age:
            raise HTTPException(status_code=400, detail=f"Applicants for this position must be at least {vac.min_age} years old.")
        if vac.max_age is not None and req.age > vac.max_age:
            raise HTTPException(status_code=400, detail=f"Applicant age exceeds maximum limit ({vac.max_age}) for this vacancy.")

        clean_email = req.email.strip().lower()

        # Check duplicate application for the same vacancy
        dup_app = (
            db.query(VacancyApplication.id)
            .filter(
                VacancyApplication.vacancy_id == vac.id,
                func.lower(VacancyApplication.email) == clean_email,
                VacancyApplication.status != VacancyApplicationStatus.WITHDRAWN,
            )
            .first()
        )
        if dup_app:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An application with this email has already been submitted for this vacancy. Use the status tracker to view or verify your application.",
            )

        # Check existing User email (never leak account PII; allow only unattached inactive Staff via acceptance flow later, block active Staff/Manager/Admin)
        existing_user = db.query(User).filter(func.lower(User.email) == clean_email).first()
        if existing_user:
            if existing_user.role != UserRole.STAFF:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This email belongs to an existing management or platform account.",
                )
            has_active_store = (
                db.query(StoreMembership.id)
                .filter(StoreMembership.user_id == existing_user.id, StoreMembership.is_active == True)
                .first()
            )
            if existing_user.is_active and has_active_store:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An active Staff account already exists for this email address.",
                )

        raw_status_token = secrets.token_urlsafe(32)
        ref_code = _gen_ref(db, VacancyApplication, "APL")
        orig_resume_name, storage_key, content_type = resume_meta

        app_obj = VacancyApplication(
            reference_code=ref_code,
            vacancy_id=vac.id,
            store_id=vac.store_id,  # Server-enforced strictly from Vacancy
            full_name=req.full_name,
            email=clean_email,
            phone=req.phone,
            age=req.age,
            employee_id=req.employee_id,
            previous_experience=req.previous_experience.strip() if req.previous_experience else None,
            skills=req.skills.strip() if req.skills else None,
            additional_info=req.additional_info.strip() if req.additional_info else None,
            resume_filename=orig_resume_name,
            resume_storage_key=storage_key,
            resume_content_type=content_type,
            status=VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
            email_verified=False,
            status_token_hash=_sha256(raw_status_token),
        )
        try:
            db.add(app_obj)
            db.flush()
            otp_code, verification_url = _issue_application_otp(db, app_obj, client_ip=client_ip)
            db.add(
                AuditLog(
                    store_id=store.id,
                    user_id=None,
                    actor_role="applicant",
                    action="VACANCY_APPLICATION_SUBMITTED",
                    entity_type="VacancyApplication",
                    entity_id=str(app_obj.id),
                    details={"reference_code": ref_code, "vacancy_id": vac.id, "job_title": vac.job_title},
                    ip_address=client_ip,
                )
            )
            db.commit()
            db.refresh(app_obj)
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An application with this email already exists for this vacancy.",
            )

        delivery = EmailService.send_vacancy_application_verification_email(
            to_email=app_obj.email,
            full_name=app_obj.full_name,
            job_title=vac.job_title,
            store_name=store.name,
            reference_code=app_obj.reference_code,
            otp_code=otp_code,
            verification_url=verification_url,
            expiry_minutes=OTP_EXPIRY_MINUTES,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=app_obj.email,
            email_type="VACANCY_EMAIL_VERIFICATION",
            subject=f"Verify your StockSense Job Application — {vac.job_title}",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "reference_code": app_obj.reference_code,
            "vacancy_id": vac.id,
            "job_title": vac.job_title,
            "store_name": store.name,
            "status": app_obj.status,
            "status_token": raw_status_token,
            "message": "Application saved. Verify your email address using the 6-digit OTP or verification link sent to your inbox.",
            "email_delivery": {
                "sent": delivery.get("sent", False),
                "configured": delivery.get("configured", False),
                "detail": delivery.get("detail"),
            },
            "submitted_at": app_obj.created_at,
        }

    @staticmethod
    def verify_application_email(
        db: Session,
        email: Optional[str],
        otp: Optional[str],
        token: Optional[str],
        application_reference: Optional[str] = None,
        client_ip: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = _utc_now()
        app_obj: Optional[VacancyApplication] = None
        verif: Optional[StaffEmailVerification] = None

        if token:
            verif = db.query(StaffEmailVerification).filter(StaffEmailVerification.token_hash == _sha256(token.strip())).first()
            if not verif or not verif.vacancy_application_id:
                raise HTTPException(status_code=400, detail="Invalid or expired verification link.")
            app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == verif.vacancy_application_id).first()
        elif email and otp:
            clean_email = email.strip().lower()
            q = db.query(VacancyApplication).filter(
                func.lower(VacancyApplication.email) == clean_email,
                VacancyApplication.status == VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
            )
            if application_reference and application_reference.strip():
                q = q.filter(VacancyApplication.reference_code == application_reference.strip().upper())
            app_obj = q.order_by(VacancyApplication.id.desc()).first()
            if app_obj:
                verif = (
                    db.query(StaffEmailVerification)
                    .filter(
                        StaffEmailVerification.vacancy_application_id == app_obj.id,
                        StaffEmailVerification.is_used == False,
                    )
                    .order_by(StaffEmailVerification.id.desc())
                    .first()
                )
        else:
            raise HTTPException(status_code=400, detail="Provide a verification token or email with 6-digit OTP.")

        if not app_obj or not verif:
            raise HTTPException(status_code=400, detail="Invalid or expired verification code.")
        if verif.is_used or verif.invalidated_at is not None or verif.verified_at is not None:
            raise HTTPException(status_code=400, detail="This verification code has already been used or superseded.")
        if _ensure_aware(verif.expires_at) <= now:
            raise HTTPException(status_code=400, detail="This verification code has expired. Please request a new code.")
        if verif.attempts >= verif.max_attempts:
            verif.is_used = True
            verif.invalidated_at = now
            db.commit()
            raise HTTPException(status_code=429, detail="Maximum verification attempts exceeded. Request a new code.")

        if otp and not token:
            if not _verify_otp_hash(otp.strip(), verif.otp_hash):
                verif.attempts += 1
                if verif.attempts >= verif.max_attempts:
                    verif.is_used = True
                    verif.invalidated_at = now
                db.commit()
                raise HTTPException(status_code=400, detail="Invalid or expired verification code.")

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        store = db.query(Store).filter(Store.id == app_obj.store_id).first()
        if not vac or vac.status != VacancyStatus.PUBLISHED or _ensure_aware(vac.application_deadline) <= now or vac.openings_filled >= vac.openings_total:
            raise HTTPException(status_code=400, detail="This vacancy is no longer open or has already closed.")

        verif.is_used = True
        verif.verified_at = now
        app_obj.email_verified = True
        app_obj.email_verified_at = now
        app_obj.status = VacancyApplicationStatus.SUBMITTED

        raw_status_token = secrets.token_urlsafe(32)
        app_obj.status_token_hash = _sha256(raw_status_token)

        db.add(
            AuditLog(
                store_id=app_obj.store_id,
                user_id=None,
                actor_role="applicant",
                action="VACANCY_EMAIL_VERIFIED",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={"reference_code": app_obj.reference_code, "vacancy_id": app_obj.vacancy_id},
                ip_address=client_ip,
            )
        )
        db.commit()
        db.refresh(app_obj)

        delivery = EmailService.send_vacancy_email_verified_notice(
            to_email=app_obj.email,
            full_name=app_obj.full_name,
            job_title=vac.job_title,
            store_name=store.name if store else "Store",
            reference_code=app_obj.reference_code,
            status_url=_build_status_url(raw_status_token),
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=app_obj.email,
            email_type="VACANCY_EMAIL_VERIFIED",
            subject=f"Application Verified & Sent to Store Manager — {vac.job_title}",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "verified": True,
            "reference_code": app_obj.reference_code,
            "job_title": vac.job_title,
            "store_name": store.name if store else "Store",
            "status": app_obj.status,
            "status_token": raw_status_token,
            "message": "Email verified! Your application has been delivered to the Store Manager for review.",
        }

    @staticmethod
    def resend_application_verification(
        db: Session,
        email: str,
        application_reference: Optional[str] = None,
        client_ip: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        q = db.query(VacancyApplication).filter(
            func.lower(VacancyApplication.email) == clean_email,
            VacancyApplication.status == VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
        )
        if application_reference and application_reference.strip():
            q = q.filter(VacancyApplication.reference_code == application_reference.strip().upper())
        app_obj = q.order_by(VacancyApplication.id.desc()).first()
        if not app_obj:
            return {
                "message": "If an unverified pending application exists for this email, a fresh verification message has been sent.",
                "email_delivery": None,
            }

        latest_verif = (
            db.query(StaffEmailVerification)
            .filter(StaffEmailVerification.vacancy_application_id == app_obj.id)
            .order_by(StaffEmailVerification.id.desc())
            .first()
        )
        if latest_verif and (_utc_now() - _ensure_aware(latest_verif.created_at)).total_seconds() < OTP_RESEND_COOLDOWN_SECONDS:
            remaining = int(OTP_RESEND_COOLDOWN_SECONDS - (_utc_now() - _ensure_aware(latest_verif.created_at)).total_seconds())
            raise HTTPException(
                status_code=429,
                detail=f"Please wait {max(1, remaining)} seconds before requesting another verification code.",
            )

        otp_code, verification_url = _issue_application_otp(db, app_obj, client_ip=client_ip)
        db.add(
            AuditLog(
                store_id=app_obj.store_id,
                user_id=None,
                actor_role="applicant",
                action="VACANCY_VERIFICATION_RESENT",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={"reference_code": app_obj.reference_code},
                ip_address=client_ip,
            )
        )
        db.commit()

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        store = db.query(Store).filter(Store.id == app_obj.store_id).first()
        delivery = EmailService.send_vacancy_application_verification_email(
            to_email=app_obj.email,
            full_name=app_obj.full_name,
            job_title=vac.job_title if vac else "Staff Position",
            store_name=store.name if store else "Store",
            reference_code=app_obj.reference_code,
            otp_code=otp_code,
            verification_url=verification_url,
            expiry_minutes=OTP_EXPIRY_MINUTES,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=app_obj.email,
            email_type="VACANCY_EMAIL_VERIFICATION",
            subject=f"Verify your StockSense Job Application — {vac.job_title if vac else 'Staff'}",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
        )
        db.commit()
        return {
            "message": "If an unverified pending application exists for this email, a fresh verification message has been sent.",
            "email_delivery": {"sent": delivery.get("sent", False), "configured": delivery.get("configured", False)},
        }

    @staticmethod
    def recover_application_status_link(db: Session, email: str) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        app_obj = (
            db.query(VacancyApplication)
            .filter(func.lower(VacancyApplication.email) == clean_email)
            .order_by(VacancyApplication.id.desc())
            .first()
        )
        if app_obj:
            raw_token = secrets.token_urlsafe(32)
            app_obj.status_token_hash = _sha256(raw_token)
            db.commit()
            vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
            store = db.query(Store).filter(Store.id == app_obj.store_id).first()
            delivery = EmailService.send_vacancy_status_recovery_email(
                to_email=app_obj.email,
                full_name=app_obj.full_name,
                reference_code=app_obj.reference_code,
                job_title=vac.job_title if vac else "Staff Position",
                store_name=store.name if store else "Store",
                status_url=_build_status_url(raw_token),
            )
            EmailService.record_delivery(
                db=db,
                recipient_email=app_obj.email,
                email_type="VACANCY_STATUS_RECOVERY",
                subject=f"StockSense Application Status Link ({app_obj.reference_code})",
                delivery_result=delivery,
                related_entity_type="VacancyApplication",
                related_entity_id=str(app_obj.id),
            )
            db.commit()
        return {
            "message": "If an application exists for that email address, a private status tracking link has been sent."
        }

    @staticmethod
    def get_application_status(db: Session, token: str) -> Dict[str, Any]:
        app_obj = (
            db.query(VacancyApplication)
            .filter(VacancyApplication.status_token_hash == _sha256(token.strip()))
            .first()
        )
        if not app_obj:
            raise HTTPException(status_code=404, detail="Invalid or expired application status token.")

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        store = db.query(Store).filter(Store.id == app_obj.store_id).first()

        is_accepted = app_obj.status == VacancyApplicationStatus.ACCEPTED
        is_rejected = app_obj.status == VacancyApplicationStatus.REJECTED
        is_shortlisted = app_obj.status == VacancyApplicationStatus.SHORTLISTED or app_obj.shortlisted_at is not None
        is_under_review = app_obj.status == VacancyApplicationStatus.UNDER_REVIEW or app_obj.reviewed_at is not None or is_shortlisted or is_accepted or is_rejected

        timeline = [
            {
                "key": "submitted",
                "label": "Application Submitted",
                "completed": True,
                "active": False,
                "failed": False,
                "timestamp": app_obj.created_at,
                "detail": f"Reference {app_obj.reference_code}",
            },
            {
                "key": "email_verified",
                "label": "Email Verified",
                "completed": app_obj.email_verified,
                "active": app_obj.status == VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
                "failed": False,
                "timestamp": app_obj.email_verified_at,
                "detail": "Email confirmed" if app_obj.email_verified else "Enter 6-digit OTP or open email link",
            },
            {
                "key": "waiting_manager",
                "label": "Waiting for Manager Review",
                "completed": app_obj.email_verified,
                "active": app_obj.status == VacancyApplicationStatus.SUBMITTED,
                "failed": False,
                "timestamp": app_obj.email_verified_at,
                "detail": f"Queued for {store.name if store else 'Store'} Manager",
            },
            {
                "key": "under_review",
                "label": "Under Review",
                "completed": is_under_review,
                "active": app_obj.status == VacancyApplicationStatus.UNDER_REVIEW,
                "failed": False,
                "timestamp": app_obj.reviewed_at,
                "detail": "Application inspected by Store Manager" if is_under_review else "Pending inspection",
            },
            {
                "key": "shortlisted",
                "label": "Shortlisted",
                "completed": is_shortlisted,
                "active": app_obj.status == VacancyApplicationStatus.SHORTLISTED,
                "failed": False,
                "timestamp": app_obj.shortlisted_at,
                "detail": "Candidate shortlisted" if is_shortlisted else "Optional selection stage",
            },
            {
                "key": "decision",
                "label": "Accepted or Rejected",
                "completed": is_accepted or is_rejected,
                "active": False,
                "failed": is_rejected,
                "timestamp": app_obj.accepted_at or app_obj.rejected_at,
                "detail": "Accepted for position" if is_accepted else ("Application rejected" if is_rejected else "Awaiting selection decision"),
            },
            {
                "key": "invitation_sent",
                "label": "Activation Email Sent",
                "completed": app_obj.invitation_sent_at is not None,
                "active": is_accepted and app_obj.invitation_sent_at is None,
                "failed": False,
                "timestamp": app_obj.invitation_sent_at,
                "detail": "Single-use password setup link issued" if app_obj.invitation_sent_at else "Issued after acceptance",
            },
            {
                "key": "activated",
                "label": "Account Activated",
                "completed": app_obj.activated_at is not None,
                "active": is_accepted and app_obj.activated_at is None,
                "failed": False,
                "timestamp": app_obj.activated_at,
                "detail": "Ready for /staff/login" if app_obj.activated_at else "Set password via activation link",
            },
        ]

        next_map = {
            VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION: "Verify your email using the 6-digit OTP or verification link.",
            VacancyApplicationStatus.SUBMITTED: "Your application is queued for the Store Manager.",
            VacancyApplicationStatus.UNDER_REVIEW: "The Store Manager is reviewing your application.",
            VacancyApplicationStatus.SHORTLISTED: "You are shortlisted. Watch your email for the final decision.",
            VacancyApplicationStatus.ACCEPTED: (
                "Your Staff account is active! Sign in at /staff/login."
                if app_obj.activated_at
                else "Open the activation link sent to your email to create your password."
            ),
            VacancyApplicationStatus.REJECTED: "Your application was not selected. Explore other open vacancies.",
            VacancyApplicationStatus.WITHDRAWN: "This application was withdrawn or cancelled.",
        }

        return {
            "reference_code": app_obj.reference_code,
            "vacancy_id": app_obj.vacancy_id,
            "job_title": vac.job_title if vac else "Staff Position",
            "store_name": store.name if store else "Store",
            "status": app_obj.status,
            "email_verified": app_obj.email_verified,
            "submitted_at": app_obj.created_at,
            "current_stage": next((s["label"] for s in timeline if s["active"]), app_obj.status.value.replace("_", " ").title()),
            "next_step": next_map.get(app_obj.status, ""),
            "rejection_reason": app_obj.rejection_reason,
            "timeline": timeline,
        }

    # =========================================================================
    # MANAGER VACANCY MANAGEMENT
    # =========================================================================
    @staticmethod
    def serialize_vacancies_batch(db: Session, pairs: List[Tuple[Vacancy, Store]]) -> List[Dict[str, Any]]:
        if not pairs:
            return []
        now = _utc_now()
        vac_ids = [v.id for v, _ in pairs]
        grouped = (
            db.query(
                VacancyApplication.vacancy_id,
                VacancyApplication.email_verified,
                VacancyApplication.status,
                func.count(VacancyApplication.id),
            )
            .filter(VacancyApplication.vacancy_id.in_(vac_ids))
            .group_by(VacancyApplication.vacancy_id, VacancyApplication.email_verified, VacancyApplication.status)
            .all()
        )
        stats_by_vac: Dict[int, Dict[str, int]] = {vid: {"total": 0, "verified": 0, "accepted": 0} for vid in vac_ids}
        for vid, is_ver, st, cnt in grouped:
            c = int(cnt or 0)
            entry = stats_by_vac[vid]
            entry["total"] += c
            if is_ver:
                entry["verified"] += c
            if st == VacancyApplicationStatus.ACCEPTED:
                entry["accepted"] += c

        out = []
        for v, store in pairs:
            st_counts = stats_by_vac.get(v.id, {"total": 0, "verified": 0, "accepted": 0})
            out.append({
                "id": v.id,
                "reference_code": v.reference_code,
                "store_id": store.id,
                "store_name": store.name,
                "store_code": store.code,
                "job_title": v.job_title,
                "openings_total": v.openings_total,
                "openings_filled": v.openings_filled,
                "openings_remaining": max(0, v.openings_total - v.openings_filled),
                "job_description": v.job_description,
                "responsibilities": v.responsibilities,
                "required_skills": v.required_skills,
                "employment_type": v.employment_type,
                "application_deadline": v.application_deadline,
                "min_age": v.min_age,
                "max_age": v.max_age,
                "min_experience": v.min_experience,
                "preferred_qualifications": v.preferred_qualifications,
                "working_hours": v.working_hours,
                "salary_range": v.salary_range,
                "additional_requirements": v.additional_requirements,
                "status": v.status,
                "effective_status": _effective_vacancy_status(v, now),
                "applicant_count": st_counts["total"],
                "verified_applicant_count": st_counts["verified"],
                "accepted_count": st_counts["accepted"],
                "published_at": v.published_at,
                "closed_at": v.closed_at,
                "admin_paused_reason": v.admin_paused_reason,
                "created_at": v.created_at,
                "updated_at": v.updated_at,
            })
        return out

    @staticmethod
    def serialize_manager_vacancy(db: Session, v: Vacancy, store: Store) -> Dict[str, Any]:
        return RecruitmentService.serialize_vacancies_batch(db, [(v, store)])[0]

    @staticmethod
    def create_vacancy(db: Session, manager: User, store: Store, req: VacancyCreate) -> Dict[str, Any]:
        now = _utc_now()
        deadline = _ensure_aware(req.application_deadline)
        if deadline <= now:
            raise HTTPException(status_code=400, detail="Application deadline must be in the future.")

        ref = _gen_ref(db, Vacancy, "VAC")
        initial_status = VacancyStatus.PUBLISHED if req.publish_immediately else VacancyStatus.DRAFT
        vac = Vacancy(
            reference_code=ref,
            store_id=store.id,  # Enforced strictly from authenticated Manager membership
            created_by_user_id=manager.id,
            job_title=req.job_title.strip(),
            openings_total=req.openings_total,
            openings_filled=0,
            job_description=req.job_description.strip(),
            responsibilities=req.responsibilities.strip(),
            required_skills=req.required_skills.strip(),
            employment_type=req.employment_type,
            application_deadline=deadline,
            min_age=req.min_age,
            max_age=req.max_age,
            min_experience=req.min_experience.strip() if req.min_experience else None,
            preferred_qualifications=req.preferred_qualifications.strip() if req.preferred_qualifications else None,
            working_hours=req.working_hours.strip() if req.working_hours else None,
            salary_range=req.salary_range.strip() if req.salary_range else None,
            additional_requirements=req.additional_requirements.strip() if req.additional_requirements else None,
            status=initial_status,
            published_at=now if initial_status == VacancyStatus.PUBLISHED else None,
        )
        db.add(vac)
        db.flush()
        db.add(
            AuditLog(
                store_id=store.id,
                user_id=manager.id,
                actor_role=manager.role.value,
                action="VACANCY_CREATED",
                entity_type="Vacancy",
                entity_id=str(vac.id),
                details={"reference_code": ref, "job_title": vac.job_title, "openings": vac.openings_total, "status": initial_status.value},
            )
        )
        db.commit()
        db.refresh(vac)
        backend_cache.invalidate_prefix("platform:")
        return RecruitmentService.serialize_manager_vacancy(db, vac, store)

    @staticmethod
    def _get_manager_vacancy_or_403(db: Session, store: Store, vacancy_id: int) -> Vacancy:
        vac = db.query(Vacancy).filter(Vacancy.id == vacancy_id).first()
        if not vac:
            raise HTTPException(status_code=404, detail="Vacancy not found.")
        if vac.store_id != store.id:
            raise HTTPException(status_code=403, detail="Access denied: vacancy belongs to another store.")
        return vac

    @staticmethod
    def update_vacancy(db: Session, manager: User, store: Store, vacancy_id: int, req: VacancyUpdate) -> Dict[str, Any]:
        vac = RecruitmentService._get_manager_vacancy_or_403(db, store, vacancy_id)
        data = req.model_dump(exclude_unset=True)

        if "openings_total" in data and data["openings_total"] < vac.openings_filled:
            raise HTTPException(
                status_code=400,
                detail=f"Total openings cannot be lower than already accepted count ({vac.openings_filled}).",
            )
        new_min = data.get("min_age", vac.min_age)
        new_max = data.get("max_age", vac.max_age)
        if new_min is not None and new_max is not None and new_min > new_max:
            raise HTTPException(status_code=400, detail="Minimum age cannot exceed maximum age.")
        if "application_deadline" in data and data["application_deadline"] is not None:
            data["application_deadline"] = _ensure_aware(data["application_deadline"])

        for k, val in data.items():
            setattr(vac, k, val.strip() if isinstance(val, str) else val)

        if vac.openings_filled >= vac.openings_total and vac.status == VacancyStatus.PUBLISHED:
            vac.status = VacancyStatus.CLOSED
            vac.closed_at = _utc_now()

        db.add(
            AuditLog(
                store_id=store.id,
                user_id=manager.id,
                actor_role=manager.role.value,
                action="VACANCY_UPDATED",
                entity_type="Vacancy",
                entity_id=str(vac.id),
                details={"reference_code": vac.reference_code, "updated_fields": sorted(data.keys())},
            )
        )
        db.commit()
        db.refresh(vac)
        backend_cache.invalidate_prefix("platform:")
        return RecruitmentService.serialize_manager_vacancy(db, vac, store)

    @staticmethod
    def change_vacancy_status(
        db: Session,
        actor: User,
        vacancy: Vacancy,
        store: Store,
        action: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = _utc_now()
        old_status = vacancy.status
        deadline = _ensure_aware(vacancy.application_deadline)

        if action == "publish":
            if vacancy.openings_filled >= vacancy.openings_total:
                raise HTTPException(status_code=400, detail="Cannot publish a vacancy with zero remaining openings.")
            if deadline <= now:
                raise HTTPException(status_code=400, detail="Update application deadline to a future date before publishing.")
            vacancy.status = VacancyStatus.PUBLISHED
            vacancy.published_at = vacancy.published_at or now
            vacancy.admin_paused_reason = None
        elif action == "pause":
            vacancy.status = VacancyStatus.PAUSED
            if actor.role == UserRole.PLATFORM_ADMIN and reason:
                vacancy.admin_paused_reason = reason.strip()
        elif action == "resume":
            if vacancy.openings_filled >= vacancy.openings_total:
                raise HTTPException(status_code=400, detail="Vacancy is full. Increase total openings before resuming.")
            if deadline <= now:
                raise HTTPException(status_code=400, detail="Application deadline has passed.")
            vacancy.status = VacancyStatus.PUBLISHED
            vacancy.published_at = vacancy.published_at or now
            vacancy.admin_paused_reason = None
        elif action == "close":
            vacancy.status = VacancyStatus.CLOSED
            vacancy.closed_at = now
        elif action == "reopen":
            if vacancy.openings_filled >= vacancy.openings_total:
                raise HTTPException(status_code=400, detail="Cannot reopen vacancy with zero available openings.")
            if deadline <= now:
                raise HTTPException(status_code=400, detail="Update application deadline to a future date before reopening.")
            vacancy.status = VacancyStatus.PUBLISHED
            vacancy.closed_at = None
            vacancy.admin_paused_reason = None

        db.add(
            AuditLog(
                store_id=store.id,
                user_id=actor.id,
                actor_role=actor.role.value,
                action="VACANCY_STATUS_CHANGED",
                entity_type="Vacancy",
                entity_id=str(vacancy.id),
                details={
                    "reference_code": vacancy.reference_code,
                    "action": action,
                    "from_status": old_status.value,
                    "to_status": vacancy.status.value,
                    "reason": reason.strip() if reason else None,
                },
            )
        )
        db.commit()
        db.refresh(vacancy)
        backend_cache.invalidate_prefix("platform:")
        return RecruitmentService.serialize_manager_vacancy(db, vacancy, store)

    # =========================================================================
    # MANAGER & PLATFORM APPLICATION REVIEW + ATOMIC ACCEPTANCE
    # =========================================================================
    @staticmethod
    def serialize_applications_batch(db: Session, apps: List[VacancyApplication]) -> List[Dict[str, Any]]:
        if not apps:
            return []
        vac_ids = {a.vacancy_id for a in apps}
        store_ids = {a.store_id for a in apps}
        user_ids = {a.reviewed_by_user_id for a in apps if a.reviewed_by_user_id} | {
            a.approved_user_id for a in apps if a.approved_user_id
        }
        app_id_strs = [str(a.id) for a in apps]

        vacs_map = {v.id: v for v in db.query(Vacancy).filter(Vacancy.id.in_(vac_ids)).all()} if vac_ids else {}
        stores_map = {s.id: s for s in db.query(Store).filter(Store.id.in_(store_ids)).all()} if store_ids else {}
        users_map = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}

        latest_email_by_id: Dict[str, EmailDeliveryLog] = {}
        if app_id_strs:
            email_rows = (
                db.query(EmailDeliveryLog)
                .filter(
                    EmailDeliveryLog.related_entity_type == "VacancyApplication",
                    EmailDeliveryLog.related_entity_id.in_(app_id_strs),
                )
                .order_by(EmailDeliveryLog.id.desc())
                .all()
            )
            for e in email_rows:
                if e.related_entity_id not in latest_email_by_id:
                    latest_email_by_id[e.related_entity_id] = e

        results = []
        for a in apps:
            vac = vacs_map.get(a.vacancy_id)
            st = stores_map.get(a.store_id)
            rev = users_map.get(a.reviewed_by_user_id) if a.reviewed_by_user_id else None
            approved_u = users_map.get(a.approved_user_id) if a.approved_user_id else None
            latest_email = latest_email_by_id.get(str(a.id))
            results.append({
                "id": a.id,
                "reference_code": a.reference_code,
                "vacancy_id": a.vacancy_id,
                "job_title": vac.job_title if vac else "Staff Position",
                "store_id": a.store_id,
                "store_name": st.name if st else "Store",
                "store_code": st.code if st else "",
                "full_name": a.full_name,
                "email": a.email,
                "phone": a.phone,
                "age": a.age,
                "employee_id": a.employee_id,
                "previous_experience": a.previous_experience,
                "skills": a.skills,
                "additional_info": a.additional_info,
                "has_resume": bool(a.resume_storage_key),
                "resume_filename": a.resume_filename,
                "status": a.status,
                "email_verified": a.email_verified,
                "email_verified_at": a.email_verified_at,
                "manager_notes": a.manager_notes,
                "rejection_reason": a.rejection_reason,
                "reviewed_by_name": rev.full_name if rev else None,
                "reviewed_at": a.reviewed_at,
                "shortlisted_at": a.shortlisted_at,
                "accepted_at": a.accepted_at,
                "rejected_at": a.rejected_at,
                "approved_user_id": a.approved_user_id,
                "requires_password_setup": approved_u.requires_password_setup if approved_u else None,
                "invitation_sent_at": a.invitation_sent_at,
                "activated_at": a.activated_at,
                "latest_email_status": latest_email.status if latest_email else None,
                "latest_email_error": latest_email.error_reason if latest_email else None,
                "created_at": a.created_at,
                "updated_at": a.updated_at,
            })
        return results

    @staticmethod
    def serialize_application(db: Session, a: VacancyApplication) -> Dict[str, Any]:
        return RecruitmentService.serialize_applications_batch(db, [a])[0]

    @staticmethod
    def list_manager_applications(
        db: Session,
        store: Store,
        vacancy_id: Optional[int] = None,
        status_filter: Optional[VacancyApplicationStatus] = None,
        search: Optional[str] = None,
    ) -> Dict[str, Any]:
        base_q = db.query(VacancyApplication).filter(
            VacancyApplication.store_id == store.id,
            VacancyApplication.email_verified == True,
            VacancyApplication.status != VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
        )
        if vacancy_id is not None:
            base_q = base_q.filter(VacancyApplication.vacancy_id == vacancy_id)

        all_verified = base_q.all()
        summary = {
            "total": len(all_verified),
            "new_submitted": sum(1 for r in all_verified if r.status == VacancyApplicationStatus.SUBMITTED),
            "under_review": sum(1 for r in all_verified if r.status == VacancyApplicationStatus.UNDER_REVIEW),
            "shortlisted": sum(1 for r in all_verified if r.status == VacancyApplicationStatus.SHORTLISTED),
            "accepted": sum(1 for r in all_verified if r.status == VacancyApplicationStatus.ACCEPTED),
            "rejected": sum(1 for r in all_verified if r.status == VacancyApplicationStatus.REJECTED),
        }

        filtered = base_q
        if status_filter is not None:
            filtered = filtered.filter(VacancyApplication.status == status_filter)
        if search and search.strip():
            s = f"%{search.strip()}%"
            filtered = filtered.filter(
                (VacancyApplication.full_name.ilike(s))
                | (VacancyApplication.email.ilike(s))
                | (VacancyApplication.phone.ilike(s))
                | (VacancyApplication.skills.ilike(s))
                | (VacancyApplication.reference_code.ilike(s))
            )
        rows = filtered.order_by(VacancyApplication.id.desc()).all()
        return {
            "summary": summary,
            "items": RecruitmentService.serialize_applications_batch(db, rows),
        }

    @staticmethod
    def get_application_detail(
        db: Session,
        actor: User,
        application_id: int,
        scoped_store: Optional[Store] = None,
    ) -> Dict[str, Any]:
        app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
        if not app_obj:
            raise HTTPException(status_code=404, detail="Application not found.")
        if scoped_store is not None and app_obj.store_id != scoped_store.id:
            raise HTTPException(status_code=403, detail="Access denied: application belongs to another store.")
        if not app_obj.email_verified:
            raise HTTPException(status_code=400, detail="Application email is not yet verified.")

        # Automatically transition SUBMITTED -> UNDER_REVIEW on first Manager review
        if scoped_store is not None and app_obj.status == VacancyApplicationStatus.SUBMITTED:
            now = _utc_now()
            app_obj.status = VacancyApplicationStatus.UNDER_REVIEW
            app_obj.reviewed_by_user_id = actor.id
            app_obj.reviewed_at = now
            db.add(
                AuditLog(
                    store_id=app_obj.store_id,
                    user_id=actor.id,
                    actor_role=actor.role.value,
                    action="VACANCY_APPLICATION_REVIEW_STARTED",
                    entity_type="VacancyApplication",
                    entity_id=str(app_obj.id),
                    details={"reference_code": app_obj.reference_code},
                )
            )
            db.commit()
            db.refresh(app_obj)

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        out = RecruitmentService.serialize_application(db, app_obj)
        email_logs = (
            db.query(EmailDeliveryLog)
            .filter(
                EmailDeliveryLog.related_entity_type == "VacancyApplication",
                EmailDeliveryLog.related_entity_id == str(app_obj.id),
            )
            .order_by(EmailDeliveryLog.id.desc())
            .all()
        )
        audit_logs = (
            db.query(AuditLog)
            .filter(
                AuditLog.entity_type == "VacancyApplication",
                AuditLog.entity_id == str(app_obj.id),
            )
            .order_by(AuditLog.id.desc())
            .all()
        )
        actor_ids = {l.user_id for l in audit_logs if l.user_id}
        actors_map = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()} if actor_ids else {}

        out.update({
            "vacancy_openings_total": vac.openings_total if vac else 0,
            "vacancy_openings_filled": vac.openings_filled if vac else 0,
            "vacancy_openings_remaining": max(0, vac.openings_total - vac.openings_filled) if vac else 0,
            "vacancy_status": vac.status if vac else VacancyStatus.CLOSED,
            "email_deliveries": [
                {
                    "id": e.id,
                    "email_type": e.email_type,
                    "status": e.status.value,
                    "attempts": e.attempts,
                    "last_attempt_at": e.last_attempt_at,
                    "delivered_at": e.delivered_at,
                    "error_reason": e.error_reason,
                }
                for e in email_logs
            ],
            "audit_history": [
                {
                    "id": l.id,
                    "action": l.action,
                    "actor_name": actors_map.get(l.user_id, l.actor_role or "System"),
                    "actor_role": l.actor_role,
                    "details": l.details,
                    "created_at": l.created_at,
                }
                for l in audit_logs
            ],
        })
        return out

    @staticmethod
    def shortlist_application(
        db: Session,
        manager: User,
        store: Store,
        application_id: int,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
        if not app_obj:
            raise HTTPException(status_code=404, detail="Application not found.")
        if app_obj.store_id != store.id:
            raise HTTPException(status_code=403, detail="Cannot shortlist application belonging to another store.")
        if not app_obj.email_verified or app_obj.status == VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION:
            raise HTTPException(status_code=400, detail="Unverified applications cannot be shortlisted.")
        if app_obj.status in {VacancyApplicationStatus.ACCEPTED, VacancyApplicationStatus.REJECTED, VacancyApplicationStatus.WITHDRAWN}:
            raise HTTPException(status_code=400, detail=f"Cannot shortlist application in status '{app_obj.status.value}'.")

        now = _utc_now()
        app_obj.status = VacancyApplicationStatus.SHORTLISTED
        app_obj.shortlisted_at = now
        app_obj.reviewed_by_user_id = manager.id
        app_obj.reviewed_at = app_obj.reviewed_at or now
        if notes is not None:
            app_obj.manager_notes = notes.strip() or None

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        db.add(
            AuditLog(
                store_id=store.id,
                user_id=manager.id,
                actor_role=manager.role.value,
                action="VACANCY_APPLICATION_SHORTLISTED",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={"reference_code": app_obj.reference_code, "vacancy_id": app_obj.vacancy_id},
            )
        )
        db.commit()
        db.refresh(app_obj)

        delivery = EmailService.send_vacancy_shortlisted_email(
            to_email=app_obj.email,
            full_name=app_obj.full_name,
            job_title=vac.job_title if vac else "Staff Position",
            store_name=store.name,
            reference_code=app_obj.reference_code,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=app_obj.email,
            email_type="VACANCY_SHORTLISTED",
            subject=f"You Were Shortlisted — {vac.job_title if vac else 'Staff'} ({store.name})",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
            triggered_by_user_id=manager.id,
        )
        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return RecruitmentService.serialize_application(db, app_obj)

    @staticmethod
    def accept_application(
        db: Session,
        actor: User,
        application_id: int,
        scoped_store: Optional[Store] = None,
        notes: Optional[str] = None,
        is_admin_override: bool = False,
    ) -> Dict[str, Any]:
        app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
        if not app_obj:
            raise HTTPException(status_code=404, detail="Application not found.")
        if scoped_store is not None and app_obj.store_id != scoped_store.id:
            raise HTTPException(status_code=403, detail="Cannot accept application belonging to another store.")
        if not app_obj.email_verified or app_obj.status == VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION:
            raise HTTPException(status_code=400, detail="Applicant email must be verified before acceptance.")
        if app_obj.status == VacancyApplicationStatus.ACCEPTED:
            raise HTTPException(status_code=400, detail="Application has already been accepted.")
        if app_obj.status in {VacancyApplicationStatus.REJECTED, VacancyApplicationStatus.WITHDRAWN}:
            raise HTTPException(status_code=400, detail=f"Cannot accept application in status '{app_obj.status.value}'.")

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        store = db.query(Store).filter(Store.id == app_obj.store_id, Store.is_active == True).first()
        if not vac or not store:
            raise HTTPException(status_code=400, detail="Associated vacancy or active store not found.")
        if vac.store_id != app_obj.store_id:
            raise HTTPException(status_code=400, detail="Application store mismatch detected.")

        now = _utc_now()
        if _ensure_aware(vac.application_deadline) <= now and not is_admin_override:
            raise HTTPException(status_code=400, detail="Cannot accept applications after the vacancy deadline.")

        # Atomic concurrency-safe conditional capacity claim
        claim_stmt = (
            update(Vacancy)
            .where(
                Vacancy.id == vac.id,
                Vacancy.status == VacancyStatus.PUBLISHED,
                Vacancy.openings_filled < Vacancy.openings_total,
            )
            .values(openings_filled=Vacancy.openings_filled + 1)
        )
        claim_res = db.execute(claim_stmt)
        if claim_res.rowcount != 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vacancy has no remaining openings or is not currently published.",
            )

        db.refresh(vac)
        if vac.openings_filled >= vac.openings_total:
            vac.status = VacancyStatus.CLOSED
            vac.closed_at = now

        clean_email = app_obj.email.strip().lower()
        existing_user = db.query(User).filter(func.lower(User.email) == clean_email).first()
        if existing_user:
            if existing_user.role != UserRole.STAFF:
                db.rollback()
                raise HTTPException(status_code=409, detail="Email belongs to a Manager or Platform Admin account and cannot be provisioned as Staff.")
            active_same_store = (
                db.query(StoreMembership)
                .filter(
                    StoreMembership.user_id == existing_user.id,
                    StoreMembership.store_id == store.id,
                    StoreMembership.is_active == True,
                )
                .first()
            )
            if active_same_store and existing_user.is_active:
                db.rollback()
                raise HTTPException(status_code=409, detail="Applicant already holds an active Staff account at this store.")
            staff_user = existing_user
            staff_user.full_name = app_obj.full_name
            staff_user.phone = app_obj.phone
            staff_user.employee_code = app_obj.employee_id or staff_user.employee_code
            staff_user.is_active = False
            staff_user.requires_password_setup = True
            staff_user.token_version = getattr(staff_user, "token_version", 0) + 1
            if not active_same_store:
                db.add(
                    StoreMembership(
                        user_id=staff_user.id,
                        store_id=store.id,
                        role=UserRole.STAFF,
                        is_default=True,
                        is_active=True,
                        started_at=now,
                    )
                )
        else:
            staff_user = User(
                email=clean_email,
                username=_generate_unique_username(db, clean_email, app_obj.full_name),
                hashed_password=get_password_hash(secrets.token_urlsafe(32)),
                full_name=app_obj.full_name,
                phone=app_obj.phone,
                employee_code=app_obj.employee_id,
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
                    store_id=store.id,
                    role=UserRole.STAFF,
                    is_default=True,
                    is_active=True,
                    started_at=now,
                )
            )

        invitation, activation_url = OnboardingService.create_invitation(
            db=db,
            user=staff_user,
            store_id=store.id,
            vacancy_application_id=app_obj.id,
            created_by_user_id=actor.id,
            ttl_hours=48,
        )

        app_obj.status = VacancyApplicationStatus.ACCEPTED
        app_obj.accepted_at = now
        app_obj.reviewed_by_user_id = actor.id
        app_obj.reviewed_at = app_obj.reviewed_at or now
        app_obj.approved_user_id = staff_user.id
        app_obj.invitation_sent_at = now
        if notes is not None:
            app_obj.manager_notes = notes.strip() or None

        db.add(
            AuditLog(
                store_id=store.id,
                user_id=actor.id,
                actor_role=actor.role.value,
                action="PLATFORM_RECRUITMENT_OVERRIDE" if is_admin_override else "VACANCY_APPLICATION_ACCEPTED",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={
                    "reference_code": app_obj.reference_code,
                    "vacancy_id": vac.id,
                    "approved_user_id": staff_user.id,
                    "openings_filled": vac.openings_filled,
                    "openings_total": vac.openings_total,
                    "override": is_admin_override,
                },
            )
        )
        db.commit()
        db.refresh(app_obj)

        invalidate_auth_cache(staff_user.id)
        invalidate_user_enrich_cache(staff_user.id)

        delivery = EmailService.send_vacancy_accepted_invitation_email(
            to_email=staff_user.email,
            full_name=staff_user.full_name,
            job_title=vac.job_title,
            employment_type=vac.employment_type.value if hasattr(vac.employment_type, "value") else str(vac.employment_type),
            working_hours=vac.working_hours,
            store_name=store.name,
            store_code=store.code,
            reference_code=app_obj.reference_code,
            activation_url=activation_url,
            expiry_hours=48,
            is_reminder=False,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=staff_user.email,
            email_type="VACANCY_ACCEPTED_INVITATION",
            subject=f"Welcome to StockSense — Activate Your {vac.job_title} Account",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
            triggered_by_user_id=actor.id,
        )
        db.commit()

        backend_cache.invalidate_prefix("platform:")
        return {
            "application": RecruitmentService.serialize_application(db, app_obj),
            "vacancy_openings_remaining": max(0, vac.openings_total - vac.openings_filled),
            "vacancy_status": vac.status.value,
            "user_id": staff_user.id,
            "username": staff_user.username,
            "invitation_expires_at": invitation.expires_at,
            "email_delivery": delivery,
            "manual_activation_url": None if delivery.get("sent") else activation_url,
        }

    @staticmethod
    def reject_application(
        db: Session,
        actor: User,
        application_id: int,
        reason: str,
        notes: Optional[str] = None,
        scoped_store: Optional[Store] = None,
        is_admin_override: bool = False,
    ) -> Dict[str, Any]:
        app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
        if not app_obj:
            raise HTTPException(status_code=404, detail="Application not found.")
        if scoped_store is not None and app_obj.store_id != scoped_store.id:
            raise HTTPException(status_code=403, detail="Cannot reject application belonging to another store.")
        if app_obj.status in {VacancyApplicationStatus.ACCEPTED, VacancyApplicationStatus.REJECTED, VacancyApplicationStatus.WITHDRAWN}:
            raise HTTPException(status_code=400, detail=f"Cannot reject application in status '{app_obj.status.value}'.")

        now = _utc_now()
        app_obj.status = VacancyApplicationStatus.REJECTED
        app_obj.rejected_at = now
        app_obj.reviewed_by_user_id = actor.id
        app_obj.reviewed_at = app_obj.reviewed_at or now
        app_obj.rejection_reason = reason.strip()
        if notes is not None:
            app_obj.manager_notes = notes.strip() or None

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        store = db.query(Store).filter(Store.id == app_obj.store_id).first()
        db.add(
            AuditLog(
                store_id=app_obj.store_id,
                user_id=actor.id,
                actor_role=actor.role.value,
                action="PLATFORM_RECRUITMENT_OVERRIDE" if is_admin_override else "VACANCY_APPLICATION_REJECTED",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={"reference_code": app_obj.reference_code, "reason": app_obj.rejection_reason, "override": is_admin_override},
            )
        )
        db.commit()
        db.refresh(app_obj)

        delivery = EmailService.send_vacancy_rejected_email(
            to_email=app_obj.email,
            full_name=app_obj.full_name,
            job_title=vac.job_title if vac else "Staff Position",
            store_name=store.name if store else "Store",
            reference_code=app_obj.reference_code,
            reason=app_obj.rejection_reason,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=app_obj.email,
            email_type="VACANCY_REJECTED",
            subject=f"StockSense Application Update — {vac.job_title if vac else 'Staff'} ({app_obj.reference_code})",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
            triggered_by_user_id=actor.id,
        )
        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return RecruitmentService.serialize_application(db, app_obj)

    @staticmethod
    def cancel_accepted_application(
        db: Session,
        actor: User,
        store: Store,
        application_id: int,
        reason: str,
        restore_opening: bool = False,
    ) -> Dict[str, Any]:
        app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
        if not app_obj:
            raise HTTPException(status_code=404, detail="Application not found.")
        if app_obj.store_id != store.id:
            raise HTTPException(status_code=403, detail="Access denied.")
        if app_obj.status != VacancyApplicationStatus.ACCEPTED:
            raise HTTPException(status_code=400, detail="Only accepted applications can be cancelled.")
        if app_obj.activated_at is not None:
            raise HTTPException(status_code=400, detail="Staff member already activated their account. Use Staff Management deactivation instead.")

        now = _utc_now()
        if app_obj.approved_user_id:
            pending_invs = (
                db.query(AccountInvitation)
                .filter(AccountInvitation.user_id == app_obj.approved_user_id, AccountInvitation.consumed_at.is_(None))
                .all()
            )
            for inv in pending_invs:
                inv.consumed_at = now
            staff_u = db.query(User).filter(User.id == app_obj.approved_user_id).first()
            if staff_u:
                staff_u.is_active = False
                staff_u.token_version = getattr(staff_u, "token_version", 0) + 1
                mems = db.query(StoreMembership).filter(StoreMembership.user_id == staff_u.id, StoreMembership.store_id == store.id).all()
                for m in mems:
                    m.is_active = False
                    m.ended_at = now
                invalidate_auth_cache(staff_u.id)
                invalidate_user_enrich_cache(staff_u.id)

        app_obj.status = VacancyApplicationStatus.WITHDRAWN
        app_obj.cancelled_at = now
        app_obj.cancellation_reason = reason.strip()

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        if vac and restore_opening and vac.openings_filled > 0:
            vac.openings_filled -= 1

        db.add(
            AuditLog(
                store_id=store.id,
                user_id=actor.id,
                actor_role=actor.role.value,
                action="VACANCY_OFFER_CANCELLED",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={
                    "reference_code": app_obj.reference_code,
                    "restore_opening": restore_opening,
                    "reason": app_obj.cancellation_reason,
                },
            )
        )
        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return {
            "message": "Accepted offer cancelled and pending invitation invalidated.",
            "restore_opening": restore_opening,
            "vacancy_openings_remaining": max(0, vac.openings_total - vac.openings_filled) if vac else 0,
        }

    @staticmethod
    def resend_application_invitation(
        db: Session,
        actor: User,
        application_id: int,
        scoped_store: Optional[Store] = None,
    ) -> Dict[str, Any]:
        app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
        if not app_obj:
            raise HTTPException(status_code=404, detail="Application not found.")
        if scoped_store is not None and app_obj.store_id != scoped_store.id:
            raise HTTPException(status_code=403, detail="Access denied.")
        if app_obj.status != VacancyApplicationStatus.ACCEPTED or not app_obj.approved_user_id:
            raise HTTPException(status_code=400, detail="Only accepted applications have pending invitations.")

        staff_user = db.query(User).filter(User.id == app_obj.approved_user_id).first()
        if not staff_user:
            raise HTTPException(status_code=404, detail="Staff user account not found.")
        if not getattr(staff_user, "requires_password_setup", False):
            raise HTTPException(status_code=400, detail="Staff member has already activated their account.")

        vac = db.query(Vacancy).filter(Vacancy.id == app_obj.vacancy_id).first()
        store = db.query(Store).filter(Store.id == app_obj.store_id).first()

        invitation, activation_url = OnboardingService.create_invitation(
            db=db,
            user=staff_user,
            store_id=app_obj.store_id,
            vacancy_application_id=app_obj.id,
            created_by_user_id=actor.id,
            ttl_hours=48,
        )
        app_obj.invitation_sent_at = _utc_now()
        db.add(
            AuditLog(
                store_id=app_obj.store_id,
                user_id=actor.id,
                actor_role=actor.role.value,
                action="VACANCY_INVITATION_RESENT",
                entity_type="VacancyApplication",
                entity_id=str(app_obj.id),
                details={"reference_code": app_obj.reference_code, "user_id": staff_user.id},
            )
        )
        db.commit()

        delivery = EmailService.send_vacancy_accepted_invitation_email(
            to_email=staff_user.email,
            full_name=staff_user.full_name,
            job_title=vac.job_title if vac else "Store Staff",
            employment_type=vac.employment_type.value if vac and hasattr(vac.employment_type, "value") else "Full-time",
            working_hours=vac.working_hours if vac else None,
            store_name=store.name if store else "StockSense Store",
            store_code=store.code if store else "",
            reference_code=app_obj.reference_code,
            activation_url=activation_url,
            expiry_hours=48,
            is_reminder=True,
        )
        EmailService.record_delivery(
            db=db,
            recipient_email=staff_user.email,
            email_type="VACANCY_INVITATION_REMINDER",
            subject=f"Reminder: Activate Your StockSense Account — {vac.job_title if vac else 'Staff'}",
            delivery_result=delivery,
            related_entity_type="VacancyApplication",
            related_entity_id=str(app_obj.id),
            triggered_by_user_id=actor.id,
        )
        db.commit()
        backend_cache.invalidate_prefix("platform:")
        return {
            "application": RecruitmentService.serialize_application(db, app_obj),
            "invitation_expires_at": invitation.expires_at,
            "email_delivery": delivery,
            "manual_activation_url": None if delivery.get("sent") else activation_url,
        }

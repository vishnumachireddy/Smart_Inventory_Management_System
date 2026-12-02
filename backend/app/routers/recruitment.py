from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.cache import backend_cache
from app.core.permissions import get_current_store, get_current_user, require_manager, require_platform_admin
from app.core.rate_limit import (
    staff_otp_rate_limiter,
    staff_register_rate_limiter,
    staff_resend_rate_limiter,
    staff_status_rate_limiter,
)
from app.database.connection import get_db
from app.models.auth import (
    AuditLog,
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
from app.schemas.recruitment import (
    ApplicationCancelAcceptedRequest,
    ApplicationRejectRequest,
    ApplicationReviewNotesRequest,
    ManagerApplicationDetail,
    ManagerApplicationItem,
    ManagerVacancyItem,
    PlatformOverrideRequest,
    PublicVacancyDetail,
    VacancyApplicationCreate,
    VacancyApplicationStatusResponse,
    VacancyApplicationSubmitResponse,
    VacancyCreate,
    VacancyEmailVerifyRequest,
    VacancyEmailVerifyResponse,
    VacancyStatusChangeRequest,
    VacancyStatusRecoverRequest,
    VacancyUpdate,
    VacancyVerificationResendRequest,
)
from app.services.recruitment_service import (
    RESUME_STORAGE_DIR,
    RecruitmentService,
    save_uploaded_resume,
)

router = APIRouter(prefix="", tags=["Store Vacancies & Recruitment"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# =============================================================================
# PUBLIC VACANCY DISCOVERY, APPLICATION, OTP VERIFICATION & STATUS
# =============================================================================


@router.get("/vacancies")
def list_public_vacancies(
    search: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    employment_type: Optional[VacancyEmploymentType] = Query(None),
    sort: str = Query("newest", pattern="^(newest|deadline)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    return RecruitmentService.list_public_vacancies(
        db=db,
        search=search,
        location=location,
        employment_type=employment_type,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/vacancies/{vacancy_id}", response_model=PublicVacancyDetail)
def get_public_vacancy_detail(
    vacancy_id: int,
    db: Session = Depends(get_db),
):
    return RecruitmentService.get_public_vacancy_detail(db, vacancy_id)


@router.post(
    "/vacancies/{vacancy_id}/apply",
    response_model=VacancyApplicationSubmitResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(staff_register_rate_limiter)],
)
async def submit_vacancy_application(
    vacancy_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _client_ip(request)
    content_type = (request.headers.get("content-type") or "").lower()
    resume_meta = (None, None, None)

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_payload = {
            "full_name": form.get("full_name") or "",
            "email": form.get("email") or "",
            "phone": form.get("phone") or "",
            "age": int(form.get("age")) if str(form.get("age") or "").isdigit() else 0,
            "employee_id": form.get("employee_id") or None,
            "previous_experience": form.get("previous_experience") or None,
            "skills": form.get("skills") or None,
            "additional_info": form.get("additional_info") or None,
            "website": form.get("website") or None,
        }
        upload = form.get("resume")
        if upload is not None and hasattr(upload, "filename") and upload.filename:
            resume_meta = await save_uploaded_resume(upload)
    else:
        try:
            raw_payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid request body.")

    try:
        validated = VacancyApplicationCreate(**raw_payload)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {"msg": "Invalid input"}
        raise HTTPException(status_code=422, detail=first_err.get("msg", "Validation error."))

    staff_register_rate_limiter.check_key(f"vacancy_apply_email:{validated.email.strip().lower()}")
    return RecruitmentService.submit_vacancy_application(
        db=db,
        vacancy_id=vacancy_id,
        req=validated,
        client_ip=ip,
        resume_meta=resume_meta,
    )


@router.post(
    "/vacancy-applications/verify-email",
    response_model=VacancyEmailVerifyResponse,
    dependencies=[Depends(staff_otp_rate_limiter)],
)
def verify_vacancy_application_email(
    req: VacancyEmailVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _client_ip(request)
    if req.email:
        staff_otp_rate_limiter.check_key(f"vacancy_otp_email:{req.email.strip().lower()}")
    return RecruitmentService.verify_application_email(
        db=db,
        email=req.email,
        otp=req.otp,
        token=req.token,
        application_reference=req.application_reference,
        client_ip=ip,
    )


@router.post(
    "/vacancy-applications/resend-verification",
    dependencies=[Depends(staff_resend_rate_limiter)],
)
def resend_vacancy_verification(
    req: VacancyVerificationResendRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _client_ip(request)
    staff_resend_rate_limiter.check_key(f"vacancy_resend_email:{req.email.strip().lower()}")
    return RecruitmentService.resend_application_verification(
        db=db,
        email=req.email,
        application_reference=req.application_reference,
        client_ip=ip,
    )


@router.get(
    "/vacancy-applications/status",
    response_model=VacancyApplicationStatusResponse,
    dependencies=[Depends(staff_status_rate_limiter)],
)
def get_vacancy_application_status(
    token: str = Query(..., min_length=16),
    db: Session = Depends(get_db),
):
    return RecruitmentService.get_application_status(db, token)


@router.post(
    "/vacancy-applications/status/recover",
    dependencies=[Depends(staff_resend_rate_limiter)],
)
def recover_vacancy_application_status(
    req: VacancyStatusRecoverRequest,
    db: Session = Depends(get_db),
):
    staff_resend_rate_limiter.check_key(f"vacancy_status_recover:{req.email.strip().lower()}")
    return RecruitmentService.recover_application_status_link(db, req.email)


# =============================================================================
# MANAGER VACANCY & APPLICATION MANAGEMENT (OWN STORE ONLY)
# =============================================================================


@router.post("/manager/vacancies", response_model=ManagerVacancyItem, status_code=status.HTTP_201_CREATED)
def create_manager_vacancy(
    req: VacancyCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.create_vacancy(db=db, manager=current_user, store=store, req=req)


@router.get("/manager/vacancies", response_model=List[ManagerVacancyItem])
def list_manager_vacancies(
    status_filter: Optional[VacancyStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    query = db.query(Vacancy).filter(Vacancy.store_id == store.id)
    if status_filter is not None:
        query = query.filter(Vacancy.status == status_filter)
    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter((Vacancy.job_title.ilike(s)) | (Vacancy.reference_code.ilike(s)))
    rows = query.order_by(Vacancy.id.desc()).all()
    return RecruitmentService.serialize_vacancies_batch(db, [(v, store) for v in rows])


@router.get("/manager/vacancies/{vacancy_id}", response_model=ManagerVacancyItem)
def get_manager_vacancy_detail(
    vacancy_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    vac = RecruitmentService._get_manager_vacancy_or_403(db, store, vacancy_id)
    return RecruitmentService.serialize_manager_vacancy(db, vac, store)


@router.patch("/manager/vacancies/{vacancy_id}", response_model=ManagerVacancyItem)
def update_manager_vacancy(
    vacancy_id: int,
    req: VacancyUpdate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.update_vacancy(db=db, manager=current_user, store=store, vacancy_id=vacancy_id, req=req)


@router.patch("/manager/vacancies/{vacancy_id}/status", response_model=ManagerVacancyItem)
def change_manager_vacancy_status(
    vacancy_id: int,
    req: VacancyStatusChangeRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    vac = RecruitmentService._get_manager_vacancy_or_403(db, store, vacancy_id)
    return RecruitmentService.change_vacancy_status(
        db=db,
        actor=current_user,
        vacancy=vac,
        store=store,
        action=req.action,
        reason=req.reason,
    )


@router.get("/manager/applications")
def list_manager_applications(
    vacancy_id: Optional[int] = Query(None),
    status_filter: Optional[VacancyApplicationStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.list_manager_applications(
        db=db,
        store=store,
        vacancy_id=vacancy_id,
        status_filter=status_filter,
        search=search,
    )


@router.get("/manager/applications/{application_id}", response_model=ManagerApplicationDetail)
def get_manager_application_detail(
    application_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.get_application_detail(
        db=db,
        actor=current_user,
        application_id=application_id,
        scoped_store=store,
    )


@router.patch("/manager/applications/{application_id}/shortlist", response_model=ManagerApplicationItem)
def shortlist_manager_application(
    application_id: int,
    req: ApplicationReviewNotesRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.shortlist_application(
        db=db,
        manager=current_user,
        store=store,
        application_id=application_id,
        notes=req.manager_notes,
    )


@router.post("/manager/applications/{application_id}/accept")
def accept_manager_application(
    application_id: int,
    req: ApplicationReviewNotesRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.accept_application(
        db=db,
        actor=current_user,
        application_id=application_id,
        scoped_store=store,
        notes=req.manager_notes,
        is_admin_override=False,
    )


@router.post("/manager/applications/{application_id}/reject", response_model=ManagerApplicationItem)
def reject_manager_application(
    application_id: int,
    req: ApplicationRejectRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.reject_application(
        db=db,
        actor=current_user,
        application_id=application_id,
        reason=req.reason,
        notes=req.manager_notes,
        scoped_store=store,
        is_admin_override=False,
    )


@router.post("/manager/applications/{application_id}/cancel")
def cancel_manager_accepted_application(
    application_id: int,
    req: ApplicationCancelAcceptedRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.cancel_accepted_application(
        db=db,
        actor=current_user,
        store=store,
        application_id=application_id,
        reason=req.reason,
        restore_opening=req.restore_opening,
    )


@router.post("/manager/applications/{application_id}/resend-invitation")
def manager_resend_application_invitation(
    application_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return RecruitmentService.resend_application_invitation(
        db=db,
        actor=current_user,
        application_id=application_id,
        scoped_store=store,
    )


@router.get("/recruitment/resumes/{application_id}")
def download_application_resume(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == UserRole.STAFF:
        raise HTTPException(status_code=403, detail="Staff cannot download candidate resumes.")

    app_obj = db.query(VacancyApplication).filter(VacancyApplication.id == application_id).first()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found.")

    if current_user.role == UserRole.MANAGER:
        has_access = (
            db.query(StoreMembership.id)
            .filter(
                StoreMembership.user_id == current_user.id,
                StoreMembership.store_id == app_obj.store_id,
                StoreMembership.is_active == True,
            )
            .first()
        )
        if not has_access:
            raise HTTPException(status_code=403, detail="Access denied: resume belongs to another store.")

    if not app_obj.resume_storage_key:
        raise HTTPException(status_code=404, detail="No resume was uploaded for this application.")

    target = (RESUME_STORAGE_DIR / app_obj.resume_storage_key).resolve()
    if not str(target).startswith(str(RESUME_STORAGE_DIR.resolve())) or not target.exists():
        raise HTTPException(status_code=404, detail="Resume file unavailable on storage.")

    return FileResponse(
        path=str(target),
        media_type=app_obj.resume_content_type or "application/octet-stream",
        filename=app_obj.resume_filename or target.name,
    )


# =============================================================================
# PLATFORM ADMIN GLOBAL RECRUITMENT OVERSIGHT
# =============================================================================


@router.get("/platform/recruitment/overview")
def get_platform_recruitment_overview(
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    cache_key = "platform:recruitment:overview"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    vac_rows = (
        db.query(
            Vacancy.status,
            func.count(Vacancy.id),
            func.coalesce(func.sum(Vacancy.openings_total), 0),
            func.coalesce(func.sum(Vacancy.openings_filled), 0),
        )
        .group_by(Vacancy.status)
        .all()
    )
    vac_counts = {}
    total_openings = 0
    filled_openings = 0
    for st, cnt, tot, fil in vac_rows:
        vac_counts[st] = int(cnt or 0)
        total_openings += int(tot or 0)
        filled_openings += int(fil or 0)

    app_counts = dict(
        db.query(VacancyApplication.status, func.count(VacancyApplication.id))
        .filter(VacancyApplication.email_verified == True)
        .group_by(VacancyApplication.status)
        .all()
    )
    total_apps = sum(int(v or 0) for v in app_counts.values())

    result = {
        "total_vacancies": sum(vac_counts.values()),
        "published_vacancies": vac_counts.get(VacancyStatus.PUBLISHED, 0),
        "paused_vacancies": vac_counts.get(VacancyStatus.PAUSED, 0),
        "closed_vacancies": vac_counts.get(VacancyStatus.CLOSED, 0),
        "total_openings": total_openings,
        "filled_openings": filled_openings,
        "remaining_openings": max(0, total_openings - filled_openings),
        "total_verified_applications": total_apps,
        "shortlisted_applications": int(app_counts.get(VacancyApplicationStatus.SHORTLISTED, 0)),
        "accepted_applications": int(app_counts.get(VacancyApplicationStatus.ACCEPTED, 0)),
        "rejected_applications": int(app_counts.get(VacancyApplicationStatus.REJECTED, 0)),
    }
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.get("/platform/recruitment/vacancies", response_model=List[ManagerVacancyItem])
def list_platform_vacancies(
    store_id: Optional[int] = Query(None),
    status_filter: Optional[VacancyStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    cache_key = f"platform:recruitment:vacancies:{store_id}:{status_filter.value if status_filter else 'all'}:{(search or '').strip().lower()}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    query = db.query(Vacancy, Store).join(Store, Store.id == Vacancy.store_id)
    if store_id is not None:
        query = query.filter(Vacancy.store_id == store_id)
    if status_filter is not None:
        query = query.filter(Vacancy.status == status_filter)
    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter(
            (Vacancy.job_title.ilike(s))
            | (Vacancy.reference_code.ilike(s))
            | (Store.name.ilike(s))
        )
    rows = query.order_by(Vacancy.id.desc()).all()
    result = RecruitmentService.serialize_vacancies_batch(db, rows)
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.patch("/platform/recruitment/vacancies/{vacancy_id}/status", response_model=ManagerVacancyItem)
def platform_change_vacancy_status(
    vacancy_id: int,
    req: VacancyStatusChangeRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    vac = db.query(Vacancy).filter(Vacancy.id == vacancy_id).first()
    if not vac:
        raise HTTPException(status_code=404, detail="Vacancy not found.")
    store = db.query(Store).filter(Store.id == vac.store_id).first()
    return RecruitmentService.change_vacancy_status(
        db=db,
        actor=current_user,
        vacancy=vac,
        store=store,
        action=req.action,
        reason=req.reason,
    )


@router.get("/platform/recruitment/applications", response_model=List[ManagerApplicationItem])
def list_platform_applications(
    store_id: Optional[int] = Query(None),
    vacancy_id: Optional[int] = Query(None),
    status_filter: Optional[VacancyApplicationStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    cache_key = f"platform:recruitment:applications:{store_id}:{vacancy_id}:{status_filter.value if status_filter else 'all'}:{(search or '').strip().lower()}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    query = db.query(VacancyApplication).filter(
        VacancyApplication.email_verified == True,
        VacancyApplication.status != VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
    )
    if store_id is not None:
        query = query.filter(VacancyApplication.store_id == store_id)
    if vacancy_id is not None:
        query = query.filter(VacancyApplication.vacancy_id == vacancy_id)
    if status_filter is not None:
        query = query.filter(VacancyApplication.status == status_filter)
    if search and search.strip():
        s = f"%{search.strip()}%"
        query = query.filter(
            (VacancyApplication.full_name.ilike(s))
            | (VacancyApplication.email.ilike(s))
            | (VacancyApplication.reference_code.ilike(s))
        )
    rows = query.order_by(VacancyApplication.id.desc()).all()
    result = RecruitmentService.serialize_applications_batch(db, rows)
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.get("/platform/recruitment/applications/{application_id}", response_model=ManagerApplicationDetail)
def get_platform_application_detail(
    application_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return RecruitmentService.get_application_detail(db=db, actor=current_user, application_id=application_id, scoped_store=None)


@router.post("/platform/recruitment/applications/{application_id}/override")
def platform_override_application(
    application_id: int,
    req: PlatformOverrideRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    if req.action == "ACCEPT":
        return RecruitmentService.accept_application(
            db=db,
            actor=current_user,
            application_id=application_id,
            scoped_store=None,
            notes=f"[Platform Admin Override] {req.reason.strip()}",
            is_admin_override=True,
        )
    return RecruitmentService.reject_application(
        db=db,
        actor=current_user,
        application_id=application_id,
        reason=req.reason.strip(),
        notes="[Platform Admin Override]",
        scoped_store=None,
        is_admin_override=True,
    )


@router.post("/platform/recruitment/applications/{application_id}/resend-invitation")
def platform_resend_application_invitation(
    application_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return RecruitmentService.resend_application_invitation(
        db=db,
        actor=current_user,
        application_id=application_id,
        scoped_store=None,
    )


@router.get("/platform/recruitment/audit-logs")
def list_platform_recruitment_audit_logs(
    store_id: Optional[int] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    cache_key = f"platform:recruitment:audit_logs:{store_id}:{limit}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    query = db.query(AuditLog).filter(AuditLog.entity_type.in_(["Vacancy", "VacancyApplication"]))
    if store_id is not None:
        query = query.filter(AuditLog.store_id == store_id)
    logs = query.order_by(AuditLog.id.desc()).limit(limit).all()
    actor_ids = {l.user_id for l in logs if l.user_id}
    store_ids = {l.store_id for l in logs if l.store_id}
    actors = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()} if actor_ids else {}
    stores = {s.id: s.name for s in db.query(Store).filter(Store.id.in_(store_ids)).all()} if store_ids else {}
    result = [
        {
            "id": l.id,
            "store_id": l.store_id,
            "store_name": stores.get(l.store_id) if l.store_id else None,
            "actor_name": actors.get(l.user_id, l.actor_role or "System"),
            "actor_role": l.actor_role,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]
    backend_cache.set(cache_key, result, ttl=15.0)
    return result

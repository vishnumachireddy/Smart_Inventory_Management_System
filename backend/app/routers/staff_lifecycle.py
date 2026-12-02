from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.cache import backend_cache
from app.core.permissions import get_current_store, require_manager, require_platform_admin
from app.core.rate_limit import (
    staff_otp_rate_limiter,
    staff_register_rate_limiter,
    staff_resend_rate_limiter,
    staff_status_rate_limiter,
)
from app.database.connection import get_db
from app.models.auth import StaffRegistrationStatus, Store, User
from app.schemas.staff_lifecycle import (
    GenericActionResponse,
    ManagerStaffRejectRequest,
    ManagerStaffRequestItem,
    ManagerStaffVerifyRequest,
    PlatformStaffApproveRequest,
    PlatformStaffApproveResponse,
    PlatformStaffBulkRequest,
    PlatformStaffRejectRequest,
    PlatformStaffRequestDetail,
    PlatformStaffRequestItem,
    PlatformStaffRequestSummary,
    PlatformStaffTransferRequest,
    PublicStoreOption,
    StaffApplicationStatusResponse,
    StaffEmailVerifyRequest,
    StaffEmailVerifyResponse,
    StaffRegistrationCreate,
    StaffRegistrationSubmitResponse,
    StaffStatusRecoverRequest,
    StaffVerificationResendRequest,
)
from app.services.staff_registration_service import StaffRegistrationService

router = APIRouter(prefix="", tags=["Staff Registration & Lifecycle"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# =============================================================================
# PUBLIC STAFF REGISTRATION, EMAIL VERIFICATION & PRIVACY-SAFE STATUS TRACKING
# =============================================================================


@router.get("/staff-registration/stores", response_model=List[PublicStoreOption])
def list_active_stores_for_staff_registration(db: Session = Depends(get_db)):
    """Public minimal list of active stores (id, name, code only)."""
    return StaffRegistrationService.list_public_stores(db)


@router.post(
    "/staff-registration/apply",
    response_model=StaffRegistrationSubmitResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(staff_register_rate_limiter)],
)
def submit_staff_registration(
    req: StaffRegistrationCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _client_ip(request)
    clean_email = req.email.strip().lower()
    staff_register_rate_limiter.check_key(f"staff_reg_email:{clean_email}")
    return StaffRegistrationService.submit_registration(db, req, client_ip=ip)


@router.post(
    "/staff-registration/verify-email",
    response_model=StaffEmailVerifyResponse,
    dependencies=[Depends(staff_otp_rate_limiter)],
)
def verify_staff_registration_email(
    req: StaffEmailVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _client_ip(request)
    if req.email:
        staff_otp_rate_limiter.check_key(f"staff_otp_email:{req.email.strip().lower()}")
    return StaffRegistrationService.verify_email(
        db=db,
        email=req.email,
        otp=req.otp,
        token=req.token,
        client_ip=ip,
    )


@router.post(
    "/staff-registration/resend-verification",
    response_model=GenericActionResponse,
    dependencies=[Depends(staff_resend_rate_limiter)],
)
def resend_staff_verification_email(
    req: StaffVerificationResendRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _client_ip(request)
    staff_resend_rate_limiter.check_key(f"staff_resend_email:{req.email.strip().lower()}")
    return StaffRegistrationService.resend_verification(db=db, email=req.email, client_ip=ip)


@router.get(
    "/staff-registration/status",
    response_model=StaffApplicationStatusResponse,
    dependencies=[Depends(staff_status_rate_limiter)],
)
def get_staff_application_status(
    token: str = Query(..., min_length=16),
    db: Session = Depends(get_db),
):
    """Look up application timeline strictly by private status token (no sequential ID enumeration)."""
    return StaffRegistrationService.get_application_status(db, token)


@router.post(
    "/staff-registration/status/recover",
    response_model=GenericActionResponse,
    dependencies=[Depends(staff_resend_rate_limiter)],
)
def recover_staff_status_link(
    req: StaffStatusRecoverRequest,
    db: Session = Depends(get_db),
):
    staff_resend_rate_limiter.check_key(f"staff_status_recover:{req.email.strip().lower()}")
    return StaffRegistrationService.recover_status_link(db, req.email)


# =============================================================================
# MANAGER PORTAL: STORE-SCOPED VERIFICATION QUEUE
# =============================================================================


@router.get("/manager/staff-requests", response_model=List[ManagerStaffRequestItem])
def list_manager_staff_requests(
    status_filter: Optional[StaffRegistrationStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.list_manager_requests(
        db=db,
        store=store,
        status_filter=status_filter,
        search=search,
    )


@router.post("/manager/staff-requests/{request_id}/verify", response_model=ManagerStaffRequestItem)
def manager_verify_staff_request(
    request_id: int,
    req: ManagerStaffVerifyRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.manager_verify_request(
        db=db,
        manager=current_user,
        store=store,
        request_id=request_id,
        notes=req.notes,
    )


@router.post("/manager/staff-requests/{request_id}/reject", response_model=ManagerStaffRequestItem)
def manager_reject_staff_request(
    request_id: int,
    req: ManagerStaffRejectRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.manager_reject_request(
        db=db,
        manager=current_user,
        store=store,
        request_id=request_id,
        reason=req.reason,
        notes=req.notes,
    )


# =============================================================================
# PLATFORM ADMIN PORTAL: FULL STAFF REQUEST GOVERNANCE & TRANSFERS
# =============================================================================


@router.get("/platform/staff-requests/summary", response_model=PlatformStaffRequestSummary)
def get_platform_staff_requests_summary(
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    cache_key = "platform:staff_requests:summary"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached
    result = StaffRegistrationService.get_platform_summary(db)
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.get("/platform/staff-requests")
def list_platform_staff_requests(
    status_filter: Optional[StaffRegistrationStatus] = Query(None, alias="status"),
    store_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    sort: str = Query("newest", pattern="^(newest|oldest)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    cache_key = (
        f"platform:staff_requests:list:{status_filter.value if status_filter else 'all'}:"
        f"{store_id}:{(search or '').strip().lower()}:{date_from or ''}:{date_to or ''}:{sort}:{page}:{page_size}"
    )
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached
    result = StaffRegistrationService.list_platform_requests(
        db=db,
        status_filter=status_filter,
        store_id=store_id,
        search=search,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    backend_cache.set(cache_key, result, ttl=15.0)
    return result


@router.get("/platform/staff-requests/{request_id}", response_model=PlatformStaffRequestDetail)
def get_platform_staff_request_detail(
    request_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.get_platform_request_detail(db, request_id)


@router.post("/platform/staff-requests/{request_id}/approve", response_model=PlatformStaffApproveResponse)
def approve_platform_staff_request(
    request_id: int,
    req: PlatformStaffApproveRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.approve_request(
        db=db,
        platform_admin=current_user,
        request_id=request_id,
        final_store_id=req.final_store_id,
        admin_notes=req.admin_notes,
        override_manager=req.override_manager,
    )


@router.post("/platform/staff-requests/{request_id}/reject", response_model=PlatformStaffRequestItem)
def reject_platform_staff_request(
    request_id: int,
    req: PlatformStaffRejectRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.reject_request(
        db=db,
        platform_admin=current_user,
        request_id=request_id,
        reason=req.reason,
        admin_notes=req.admin_notes,
    )


@router.post("/platform/staff-requests/{request_id}/resend-verification")
def platform_resend_staff_verification(
    request_id: int,
    request: Request,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    from app.models.auth import StaffRegistrationRequest

    reg = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.id == request_id).first()
    if not reg:
        raise HTTPException(status_code=404, detail="Staff registration request not found.")
    return StaffRegistrationService.resend_verification(
        db=db,
        email=reg.email,
        client_ip=_client_ip(request),
        admin_actor=current_user,
    )


@router.post("/platform/staff-requests/{request_id}/resend-invitation")
def platform_resend_staff_invitation(
    request_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.resend_invitation(db=db, platform_admin=current_user, request_id=request_id)


@router.post("/platform/staff-requests/bulk")
def platform_bulk_staff_requests(
    req: PlatformStaffBulkRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.bulk_process(db=db, platform_admin=current_user, req=req)


@router.post("/platform/staff-requests/{request_id}/anonymize")
def platform_anonymize_staff_request(
    request_id: int,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.anonymize_request(db=db, platform_admin=current_user, request_id=request_id)


@router.post("/platform/users/{user_id}/transfer")
def platform_transfer_staff_store(
    user_id: int,
    req: PlatformStaffTransferRequest,
    current_user: User = Depends(require_platform_admin),
    db: Session = Depends(get_db),
):
    return StaffRegistrationService.transfer_staff_store(
        db=db,
        platform_admin=current_user,
        user_id=user_id,
        target_store_id=req.target_store_id,
        reason=req.reason,
    )

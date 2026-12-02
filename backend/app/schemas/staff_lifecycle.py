import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.auth import EmailDeliveryStatus, StaffRegistrationStatus


def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned


class PublicStoreOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class StaffRegistrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=30)
    age: int = Field(..., ge=16, le=100)
    requested_store_id: int = Field(..., ge=1)
    employee_id: Optional[str] = Field(None, max_length=64)
    additional_info: Optional[str] = Field(None, max_length=1500)
    website: Optional[str] = Field(None, max_length=120)  # Honeypot anti-bot field

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = _clean_text(v) or ""
        if len(cleaned) < 2 or not re.match(r"^[A-Za-z][A-Za-z\s.'-]{1,119}$", cleaned):
            raise ValueError("Please enter a valid full name (letters, spaces, hyphens, apostrophes).")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        cleaned = re.sub(r"\s+", " ", v).strip()
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 7 or len(digits) > 15 or not re.match(r"^[+0-9()\-\s.]{7,30}$", cleaned):
            raise ValueError("Please enter a valid phone number (7 to 15 digits).")
        return cleaned

    @field_validator("employee_id")
    @classmethod
    def validate_employee_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        if not re.match(r"^[A-Za-z0-9_.\-]{2,64}$", cleaned):
            raise ValueError("Employee ID may contain only letters, numbers, '-', '_', and '.'.")
        return cleaned


class StaffRegistrationSubmitResponse(BaseModel):
    reference_code: str
    status: StaffRegistrationStatus
    requested_store_name: str
    status_token: str
    message: str
    email_delivery: Dict[str, Any]
    submitted_at: datetime


class StaffEmailVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Optional[EmailStr] = None
    otp: Optional[str] = Field(None, min_length=6, max_length=12)
    token: Optional[str] = Field(None, min_length=16, max_length=256)


class StaffEmailVerifyResponse(BaseModel):
    verified: bool
    reference_code: str
    status: StaffRegistrationStatus
    status_token: str
    message: str


class StaffVerificationResendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class StaffStatusRecoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class GenericActionResponse(BaseModel):
    message: str
    email_delivery: Optional[Dict[str, Any]] = None


class StatusTimelineStep(BaseModel):
    key: str
    label: str
    completed: bool
    active: bool
    failed: bool = False
    timestamp: Optional[datetime] = None
    detail: Optional[str] = None


class StaffApplicationStatusResponse(BaseModel):
    reference_code: str
    status: StaffRegistrationStatus
    requested_store_name: str
    assigned_store_name: Optional[str] = None
    email_verified: bool
    submitted_at: datetime
    current_stage: str
    rejection_reason: Optional[str] = None
    next_required_action: str
    timeline: List[StatusTimelineStep]


class ManagerStaffVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: Optional[str] = Field(None, max_length=1000)


class ManagerStaffRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=1000)
    notes: Optional[str] = Field(None, max_length=1000)


class ManagerStaffRequestItem(BaseModel):
    id: int
    reference_code: str
    full_name: str
    email: str
    phone: str
    employee_id: Optional[str] = None
    additional_info: Optional[str] = None
    requested_store_id: int
    requested_store_name: str
    status: StaffRegistrationStatus
    email_verified: bool
    email_verified_at: Optional[datetime] = None
    manager_decision: Optional[str] = None
    manager_verified_at: Optional[datetime] = None
    manager_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PlatformStaffApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    final_store_id: Optional[int] = Field(None, ge=1)
    admin_notes: Optional[str] = Field(None, max_length=1500)
    override_manager: bool = False


class PlatformStaffRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=1500)
    admin_notes: Optional[str] = Field(None, max_length=1500)


class PlatformStaffBulkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_ids: List[int] = Field(..., min_length=1, max_length=100)
    action: str = Field(..., pattern="^(REJECT|EXPIRE)$")
    reason: Optional[str] = Field(None, max_length=1000)
    confirm: bool = False


class PlatformStaffTransferRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_store_id: int = Field(..., ge=1)
    reason: Optional[str] = Field(None, max_length=500)


class PlatformStaffRequestSummary(BaseModel):
    total: int
    pending_email_verification: int
    pending_manager_verification: int
    pending_admin_approval: int
    approved: int
    rejected: int
    expired: int


class PlatformStaffRequestItem(BaseModel):
    id: int
    reference_code: str
    full_name: str
    email: str
    phone: str
    employee_id: Optional[str] = None
    additional_info: Optional[str] = None
    requested_store_id: int
    requested_store_name: str
    requested_store_code: str
    final_store_id: Optional[int] = None
    final_store_name: Optional[str] = None
    final_store_code: Optional[str] = None
    status: StaffRegistrationStatus
    email_verified: bool
    email_verified_at: Optional[datetime] = None
    manager_decision: Optional[str] = None
    manager_verified_by_name: Optional[str] = None
    manager_verified_at: Optional[datetime] = None
    manager_notes: Optional[str] = None
    admin_reviewed_by_name: Optional[str] = None
    admin_reviewed_at: Optional[datetime] = None
    admin_override_manager: bool = False
    admin_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    approved_user_id: Optional[int] = None
    approved_user_active: Optional[bool] = None
    requires_password_setup: Optional[bool] = None
    invitation_sent_at: Optional[datetime] = None
    activated_at: Optional[datetime] = None
    store_has_active_manager: bool = True
    latest_email_status: Optional[EmailDeliveryStatus] = None
    latest_email_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PlatformStaffRequestDetail(PlatformStaffRequestItem):
    age: int
    anonymized_at: Optional[datetime] = None
    retention_expires_at: Optional[datetime] = None
    pending_invitation_expires_at: Optional[datetime] = None
    audit_history: List[Dict[str, Any]] = []
    email_deliveries: List[Dict[str, Any]] = []


class PlatformStaffApproveResponse(BaseModel):
    request: PlatformStaffRequestItem
    user_id: int
    username: str
    email: str
    store_id: int
    store_name: str
    store_code: str
    invitation_expires_at: datetime
    email_delivery: Dict[str, Any]
    manual_activation_url: Optional[str] = None


class StaffDeactivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Optional[str] = Field(None, max_length=500)


class StaffReactivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    require_password_reset: bool = False
    notes: Optional[str] = Field(None, max_length=500)

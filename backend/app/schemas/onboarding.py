from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.models.auth import OnboardingStatus, UserRole


class StoreApplicationCreate(BaseModel):
    store_name: str = Field(..., min_length=2, max_length=255)
    business_type: str = Field(..., min_length=2, max_length=100)
    address: str = Field(..., min_length=4, max_length=500)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    country: str = Field(..., min_length=2, max_length=100)
    business_email: EmailStr
    business_phone: str = Field(..., min_length=5, max_length=50)
    owner_full_name: str = Field(..., min_length=2, max_length=255)
    contact_email: EmailStr
    contact_phone: str = Field(..., min_length=5, max_length=50)
    preferred_username: str = Field(..., min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9_.-]+$")
    additional_info: Optional[str] = Field(None, max_length=2000)


class StoreApplicationSubmitResponse(BaseModel):
    reference_code: str
    status: OnboardingStatus
    store_name: str
    message: str
    email_delivery: Dict[str, Any]
    submitted_at: datetime


class StoreApplicationDecisionRequest(BaseModel):
    notes: Optional[str] = Field(None, max_length=2000)


class StoreApplicationRejectRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=2000)


class StoreApplicationInfoRequest(BaseModel):
    notes: str = Field(..., min_length=3, max_length=2000)


class StoreApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_code: str
    store_name: str
    business_type: str
    address: str
    city: str
    state: str
    country: str
    business_email: str
    business_phone: str
    owner_full_name: str
    contact_email: str
    contact_phone: str
    preferred_username: str
    additional_info: Optional[str] = None
    status: OnboardingStatus
    review_notes: Optional[str] = None
    reviewed_by_user_id: Optional[int] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    approved_store_id: Optional[int] = None
    approved_store_code: Optional[str] = None
    approved_user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class StoreApplicationDetailResponse(StoreApplicationResponse):
    audit_history: List[Dict[str, Any]] = []
    pending_invitation_expires_at: Optional[datetime] = None


class ApproveApplicationResponse(BaseModel):
    application: StoreApplicationResponse
    store_id: int
    store_code: str
    store_name: str
    manager_user_id: int
    manager_email: str
    activation_url: str
    expires_at: datetime
    email_delivery: Dict[str, Any]


class InvitationVerifyResponse(BaseModel):
    valid: bool
    email: str
    full_name: str
    username: str
    role: UserRole
    store_name: str
    expires_at: datetime


class AccountActivateRequest(BaseModel):
    token: str = Field(..., min_length=16)
    password: str = Field(..., min_length=6, max_length=128)


class AccountActivateResponse(BaseModel):
    message: str
    role: UserRole
    login_portal: str


class PlatformDashboardResponse(BaseModel):
    total_stores: int
    active_stores: int
    pending_applications: int
    under_review_applications: int
    info_requested_applications: int
    approved_applications: int
    rejected_applications: int
    total_active_store_accounts: int
    recent_applications: List[StoreApplicationResponse]
    recent_audit_logs: List[Dict[str, Any]]

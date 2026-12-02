from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.models.auth import UserRole


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: "UserResponse"


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    exp: Optional[int] = None
    type: Optional[str] = None


class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: str = Field(..., min_length=1, max_length=255)
    role: UserRole = UserRole.STAFF


class UserCreate(UserBase):
    password: Optional[str] = Field(None, min_length=6, max_length=128)
    store_name: Optional[str] = None
    store_id: Optional[int] = None
    send_invite: bool = True


class UserLogin(BaseModel):
    username_or_email: str
    password: str


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None


class StoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    currency: str
    tax_rate: float
    is_active: bool
    created_at: datetime


class StoreCreate(BaseModel):
    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    currency: str = "USD"
    tax_rate: float = 0.08


class StoreUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    currency: Optional[str] = None
    tax_rate: Optional[float] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    full_name: str
    phone: Optional[str] = None
    employee_code: Optional[str] = None
    role: UserRole
    is_active: bool
    is_superuser: bool
    requires_password_setup: bool = False
    last_login: Optional[datetime] = None
    deactivated_at: Optional[datetime] = None
    deactivation_reason: Optional[str] = None
    reactivated_at: Optional[datetime] = None
    created_at: datetime
    stores: List[StoreResponse] = []
    activation_url: Optional[str] = None
    invitation_expires_at: Optional[datetime] = None
    email_delivery: Optional[Dict[str, Any]] = None
    activity_summary: Optional[Dict[str, Any]] = None
    recent_audit_logs: List[Dict[str, Any]] = []


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class AuditLogResponse(BaseModel):
    id: int
    store_id: Optional[int] = None
    store_name: Optional[str] = None
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    created_at: datetime


class StaffUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, min_length=3, max_length=100)
    role: Optional[UserRole] = None
    store_id: Optional[int] = None


class ColleagueManagerInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str


class StoreTeamResponse(BaseModel):
    store: StoreResponse
    staff: List[UserResponse]
    other_managers: List[ColleagueManagerInfo]


class PlatformUserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: str = Field(..., min_length=1, max_length=255)
    role: UserRole = UserRole.STAFF
    store_id: int


class PlatformUserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, min_length=3, max_length=100)
    role: Optional[UserRole] = None
    store_id: Optional[int] = None
    is_active: Optional[bool] = None


class ManagerOverviewResponse(BaseModel):
    total_stores: int
    active_stores: int
    total_users: int
    active_users: int
    manager_count: int
    staff_count: int
    total_revenue_all_stores: float
    total_sales_count: int
    total_products_all_stores: int
    recent_audit_count: int

import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.auth import (
    EmailDeliveryStatus,
    VacancyApplicationStatus,
    VacancyEmploymentType,
    VacancyStatus,
)


def _clean_line(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    return re.sub(r"\s+", " ", v).strip()


class VacancyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_title: str = Field(..., min_length=2, max_length=200)
    openings_total: int = Field(..., ge=1, le=500)
    job_description: str = Field(..., min_length=10, max_length=5000)
    responsibilities: str = Field(..., min_length=5, max_length=5000)
    required_skills: str = Field(..., min_length=2, max_length=3000)
    employment_type: VacancyEmploymentType = VacancyEmploymentType.FULL_TIME
    application_deadline: datetime

    min_age: Optional[int] = Field(None, ge=16, le=90)
    max_age: Optional[int] = Field(None, ge=16, le=100)
    min_experience: Optional[str] = Field(None, max_length=120)
    preferred_qualifications: Optional[str] = Field(None, max_length=3000)
    working_hours: Optional[str] = Field(None, max_length=160)
    salary_range: Optional[str] = Field(None, max_length=120)
    additional_requirements: Optional[str] = Field(None, max_length=3000)
    publish_immediately: bool = False

    @model_validator(mode="after")
    def _validate_age_bounds(self) -> "VacancyCreate":
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("Minimum age cannot exceed maximum age.")
        return self


class VacancyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_title: Optional[str] = Field(None, min_length=2, max_length=200)
    openings_total: Optional[int] = Field(None, ge=1, le=500)
    job_description: Optional[str] = Field(None, min_length=10, max_length=5000)
    responsibilities: Optional[str] = Field(None, min_length=5, max_length=5000)
    required_skills: Optional[str] = Field(None, min_length=2, max_length=3000)
    employment_type: Optional[VacancyEmploymentType] = None
    application_deadline: Optional[datetime] = None

    min_age: Optional[int] = Field(None, ge=16, le=90)
    max_age: Optional[int] = Field(None, ge=16, le=100)
    min_experience: Optional[str] = Field(None, max_length=120)
    preferred_qualifications: Optional[str] = Field(None, max_length=3000)
    working_hours: Optional[str] = Field(None, max_length=160)
    salary_range: Optional[str] = Field(None, max_length=120)
    additional_requirements: Optional[str] = Field(None, max_length=3000)

    @model_validator(mode="after")
    def _validate_age_bounds(self) -> "VacancyUpdate":
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("Minimum age cannot exceed maximum age.")
        return self


class VacancyStatusChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(..., pattern="^(publish|pause|resume|close|reopen)$")
    reason: Optional[str] = Field(None, max_length=500)


class PublicVacancyItem(BaseModel):
    id: int
    reference_code: str
    job_title: str
    store_id: int
    store_name: str
    store_code: str
    store_location: str
    employment_type: VacancyEmploymentType
    openings_total: int
    openings_remaining: int
    required_skills: str
    min_experience: Optional[str] = None
    salary_range: Optional[str] = None
    working_hours: Optional[str] = None
    application_deadline: datetime
    short_description: str
    published_at: Optional[datetime] = None
    created_at: datetime


class PublicVacancyDetail(PublicVacancyItem):
    job_description: str
    responsibilities: str
    preferred_qualifications: Optional[str] = None
    additional_requirements: Optional[str] = None
    min_age: Optional[int] = None
    max_age: Optional[int] = None


class ManagerVacancyItem(BaseModel):
    id: int
    reference_code: str
    store_id: int
    store_name: str
    store_code: str
    job_title: str
    openings_total: int
    openings_filled: int
    openings_remaining: int
    job_description: str
    responsibilities: str
    required_skills: str
    employment_type: VacancyEmploymentType
    application_deadline: datetime
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    min_experience: Optional[str] = None
    preferred_qualifications: Optional[str] = None
    working_hours: Optional[str] = None
    salary_range: Optional[str] = None
    additional_requirements: Optional[str] = None
    status: VacancyStatus
    effective_status: str
    applicant_count: int = 0
    verified_applicant_count: int = 0
    accepted_count: int = 0
    published_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    admin_paused_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class VacancyApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=30)
    age: int = Field(..., ge=16, le=100)
    employee_id: Optional[str] = Field(None, max_length=64)
    previous_experience: Optional[str] = Field(None, max_length=2000)
    skills: Optional[str] = Field(None, max_length=1500)
    additional_info: Optional[str] = Field(None, max_length=1500)
    website: Optional[str] = Field(None, max_length=120)  # Honeypot anti-spam field

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = _clean_line(v) or ""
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


class VacancyApplicationSubmitResponse(BaseModel):
    reference_code: str
    vacancy_id: int
    job_title: str
    store_name: str
    status: VacancyApplicationStatus
    status_token: str
    message: str
    email_delivery: Dict[str, Any]
    submitted_at: datetime


class VacancyEmailVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Optional[EmailStr] = None
    otp: Optional[str] = Field(None, min_length=6, max_length=12)
    token: Optional[str] = Field(None, min_length=16, max_length=256)
    application_reference: Optional[str] = Field(None, max_length=40)


class VacancyEmailVerifyResponse(BaseModel):
    verified: bool
    reference_code: str
    job_title: str
    store_name: str
    status: VacancyApplicationStatus
    status_token: str
    message: str


class VacancyVerificationResendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    application_reference: Optional[str] = Field(None, max_length=40)


class VacancyStatusRecoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class VacancyStatusTimelineStep(BaseModel):
    key: str
    label: str
    completed: bool
    active: bool
    failed: bool = False
    timestamp: Optional[datetime] = None
    detail: Optional[str] = None


class VacancyApplicationStatusResponse(BaseModel):
    reference_code: str
    vacancy_id: int
    job_title: str
    store_name: str
    status: VacancyApplicationStatus
    email_verified: bool
    submitted_at: datetime
    current_stage: str
    next_step: str
    rejection_reason: Optional[str] = None
    timeline: List[VacancyStatusTimelineStep]


class ApplicationReviewNotesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manager_notes: Optional[str] = Field(None, max_length=2000)


class ApplicationRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=1500)
    manager_notes: Optional[str] = Field(None, max_length=2000)


class ApplicationCancelAcceptedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=1000)
    restore_opening: bool = False


class PlatformOverrideRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(..., pattern="^(ACCEPT|REJECT)$")
    reason: str = Field(..., min_length=5, max_length=1500)


class ManagerApplicationSummary(BaseModel):
    total: int
    new_submitted: int
    under_review: int
    shortlisted: int
    accepted: int
    rejected: int


class ManagerApplicationItem(BaseModel):
    id: int
    reference_code: str
    vacancy_id: int
    job_title: str
    store_id: int
    store_name: str
    store_code: str
    full_name: str
    email: str
    phone: str
    age: int
    employee_id: Optional[str] = None
    previous_experience: Optional[str] = None
    skills: Optional[str] = None
    additional_info: Optional[str] = None
    has_resume: bool = False
    resume_filename: Optional[str] = None
    status: VacancyApplicationStatus
    email_verified: bool
    email_verified_at: Optional[datetime] = None
    manager_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    shortlisted_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None
    approved_user_id: Optional[int] = None
    requires_password_setup: Optional[bool] = None
    invitation_sent_at: Optional[datetime] = None
    activated_at: Optional[datetime] = None
    latest_email_status: Optional[EmailDeliveryStatus] = None
    latest_email_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ManagerApplicationDetail(ManagerApplicationItem):
    vacancy_openings_total: int
    vacancy_openings_filled: int
    vacancy_openings_remaining: int
    vacancy_status: VacancyStatus
    email_deliveries: List[Dict[str, Any]] = []
    audit_history: List[Dict[str, Any]] = []

import enum
from typing import Optional, List
from datetime import datetime
from sqlalchemy import String, Boolean, Integer, DateTime, ForeignKey, Enum as SQLEnum, Text, JSON, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, TimestampMixin


class UserRole(str, enum.Enum):
    PLATFORM_ADMIN = "platform_admin"
    MANAGER = "manager"
    STAFF = "staff"


class OnboardingStatus(str, enum.Enum):
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    INFORMATION_REQUESTED = "INFORMATION_REQUESTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class StaffRegistrationStatus(str, enum.Enum):
    PENDING_EMAIL_VERIFICATION = "PENDING_EMAIL_VERIFICATION"
    PENDING_MANAGER_VERIFICATION = "PENDING_MANAGER_VERIFICATION"
    PENDING_ADMIN_APPROVAL = "PENDING_ADMIN_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class EmailDeliveryStatus(str, enum.Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"


class VacancyStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    PAUSED = "PAUSED"
    CLOSED = "CLOSED"
    EXPIRED = "EXPIRED"


class VacancyEmploymentType(str, enum.Enum):
    FULL_TIME = "Full-time"
    PART_TIME = "Part-time"
    TEMPORARY = "Temporary"
    CONTRACT = "Contract"


class VacancyApplicationStatus(str, enum.Enum):
    PENDING_EMAIL_VERIFICATION = "PENDING_EMAIL_VERIFICATION"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    SHORTLISTED = "SHORTLISTED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    employee_code: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    role: Mapped[UserRole] = mapped_column(SQLEnum(UserRole), default=UserRole.STAFF, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_password_setup: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deactivated_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deactivation_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    reactivated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reactivated_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    memberships: Mapped[List["StoreMembership"]] = relationship("StoreMembership", back_populates="user", cascade="all, delete-orphan")


class Store(Base, TimestampMixin):
    __tablename__ = "stores"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    tax_rate: Mapped[float] = mapped_column(default=0.08, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    memberships: Mapped[List["StoreMembership"]] = relationship("StoreMembership", back_populates="store", cascade="all, delete-orphan")


class StoreMembership(Base, TimestampMixin):
    __tablename__ = "store_memberships"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[UserRole] = mapped_column(SQLEnum(UserRole), default=UserRole.STAFF, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="memberships")
    store: Mapped["Store"] = relationship("Store", back_populates="memberships")


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    store_id: Mapped[Optional[int]] = mapped_column(ForeignKey("stores.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)


class StoreApplication(Base, TimestampMixin):
    __tablename__ = "store_applications"

    reference_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    # Business details
    store_name: Mapped[str] = mapped_column(String(255), nullable=False)
    business_type: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    business_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    business_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    # Owner details
    owner_full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    # Account preferences
    preferred_username: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    additional_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Workflow state
    status: Mapped[OnboardingStatus] = mapped_column(
        SQLEnum(OnboardingStatus), default=OnboardingStatus.PENDING, index=True, nullable=False
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_store_id: Mapped[Optional[int]] = mapped_column(ForeignKey("stores.id", ondelete="SET NULL"), nullable=True)
    approved_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class StaffRegistrationRequest(Base, TimestampMixin):
    __tablename__ = "staff_registration_requests"
    __table_args__ = (
        Index(
            "ix_uq_staff_reg_active_email",
            "email",
            unique=True,
            sqlite_where=text(
                "status IN ('PENDING_EMAIL_VERIFICATION', 'PENDING_MANAGER_VERIFICATION', 'PENDING_ADMIN_APPROVAL', 'APPROVED')"
            ),
            postgresql_where=text(
                "status IN ('PENDING_EMAIL_VERIFICATION', 'PENDING_MANAGER_VERIFICATION', 'PENDING_ADMIN_APPROVAL', 'APPROVED')"
            ),
        ),
    )

    reference_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    employee_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    additional_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    requested_store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="RESTRICT"), index=True, nullable=False)
    final_store_id: Mapped[Optional[int]] = mapped_column(ForeignKey("stores.id", ondelete="SET NULL"), index=True, nullable=True)

    status: Mapped[StaffRegistrationStatus] = mapped_column(
        SQLEnum(StaffRegistrationStatus),
        default=StaffRegistrationStatus.PENDING_EMAIL_VERIFICATION,
        index=True,
        nullable=False,
    )
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    manager_verified_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    manager_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    manager_decision: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    manager_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    admin_reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    admin_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_override_manager: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    approved_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    invitation_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status_token_hash: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)
    retention_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    anonymized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Vacancy(Base, TimestampMixin):
    __tablename__ = "vacancies"

    reference_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)

    job_title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    openings_total: Mapped[int] = mapped_column(Integer, nullable=False)
    openings_filled: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    responsibilities: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[str] = mapped_column(Text, nullable=False)
    employment_type: Mapped[VacancyEmploymentType] = mapped_column(
        SQLEnum(VacancyEmploymentType), default=VacancyEmploymentType.FULL_TIME, index=True, nullable=False
    )
    application_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)

    min_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_experience: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    preferred_qualifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    working_hours: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    salary_range: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    additional_requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status: Mapped[VacancyStatus] = mapped_column(
        SQLEnum(VacancyStatus), default=VacancyStatus.DRAFT, index=True, nullable=False
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_paused_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    store: Mapped["Store"] = relationship("Store")
    applications: Mapped[List["VacancyApplication"]] = relationship(
        "VacancyApplication", back_populates="vacancy", cascade="all, delete-orphan"
    )


class VacancyApplication(Base, TimestampMixin):
    __tablename__ = "vacancy_applications"
    __table_args__ = (
        Index(
            "ix_uq_vacancy_app_active_email",
            "vacancy_id",
            "email",
            unique=True,
            sqlite_where=text("status != 'WITHDRAWN'"),
            postgresql_where=text("status != 'WITHDRAWN'"),
        ),
    )

    reference_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    vacancy_id: Mapped[int] = mapped_column(ForeignKey("vacancies.id", ondelete="CASCADE"), index=True, nullable=False)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), index=True, nullable=False)

    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    employee_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    previous_experience: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    skills: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    additional_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    resume_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    resume_storage_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    resume_content_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    status: Mapped[VacancyApplicationStatus] = mapped_column(
        SQLEnum(VacancyApplicationStatus),
        default=VacancyApplicationStatus.PENDING_EMAIL_VERIFICATION,
        index=True,
        nullable=False,
    )
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status_token_hash: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)

    manager_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    shortlisted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    approved_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    invitation_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    vacancy: Mapped["Vacancy"] = relationship("Vacancy", back_populates="applications")


class StaffEmailVerification(Base, TimestampMixin):
    __tablename__ = "staff_email_verifications"

    registration_request_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("staff_registration_requests.id", ondelete="CASCADE"), index=True, nullable=True
    )
    vacancy_application_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vacancy_applications.id", ondelete="CASCADE"), index=True, nullable=True
    )
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    invalidated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    requested_ip: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)


class EmailDeliveryLog(Base, TimestampMixin):
    __tablename__ = "email_delivery_logs"

    recipient_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    email_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[EmailDeliveryStatus] = mapped_column(
        SQLEnum(EmailDeliveryStatus), default=EmailDeliveryStatus.PENDING, index=True, nullable=False
    )
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    related_entity_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    related_entity_id: Mapped[Optional[str]] = mapped_column(String(80), index=True, nullable=True)
    triggered_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class AccountInvitation(Base, TimestampMixin):
    __tablename__ = "account_invitations"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    store_id: Mapped[Optional[int]] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=True, index=True)
    application_id: Mapped[Optional[int]] = mapped_column(ForeignKey("store_applications.id", ondelete="SET NULL"), nullable=True)
    staff_request_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("staff_registration_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    vacancy_application_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vacancy_applications.id", ondelete="SET NULL"), nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

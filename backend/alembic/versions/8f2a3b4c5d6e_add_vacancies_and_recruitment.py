"""add vacancies and vacancy applications recruitment system

Revision ID: 8f2a3b4c5d6e
Revises: 8e1f2a3b4c5d
Create Date: 2026-12-02
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "8f2a3b4c5d6e"
down_revision = "8e1f2a3b4c5d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "vacancies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_code", sa.String(length=40), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("job_title", sa.String(length=200), nullable=False),
        sa.Column("openings_total", sa.Integer(), nullable=False),
        sa.Column("openings_filled", sa.Integer(), server_default="0", nullable=False),
        sa.Column("job_description", sa.Text(), nullable=False),
        sa.Column("responsibilities", sa.Text(), nullable=False),
        sa.Column("required_skills", sa.Text(), nullable=False),
        sa.Column(
            "employment_type",
            sa.Enum("FULL_TIME", "PART_TIME", "TEMPORARY", "CONTRACT", name="vacancyemploymenttype"),
            nullable=False,
        ),
        sa.Column("application_deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column("min_age", sa.Integer(), nullable=True),
        sa.Column("max_age", sa.Integer(), nullable=True),
        sa.Column("min_experience", sa.String(length=120), nullable=True),
        sa.Column("preferred_qualifications", sa.Text(), nullable=True),
        sa.Column("working_hours", sa.String(length=160), nullable=True),
        sa.Column("salary_range", sa.String(length=120), nullable=True),
        sa.Column("additional_requirements", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "PUBLISHED", "PAUSED", "CLOSED", "EXPIRED", name="vacancystatus"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admin_paused_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vacancies_id", "vacancies", ["id"], unique=False)
    op.create_index("ix_vacancies_reference_code", "vacancies", ["reference_code"], unique=True)
    op.create_index("ix_vacancies_store_id", "vacancies", ["store_id"], unique=False)
    op.create_index("ix_vacancies_created_by_user_id", "vacancies", ["created_by_user_id"], unique=False)
    op.create_index("ix_vacancies_job_title", "vacancies", ["job_title"], unique=False)
    op.create_index("ix_vacancies_employment_type", "vacancies", ["employment_type"], unique=False)
    op.create_index("ix_vacancies_application_deadline", "vacancies", ["application_deadline"], unique=False)
    op.create_index("ix_vacancies_status", "vacancies", ["status"], unique=False)

    op.create_table(
        "vacancy_applications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_code", sa.String(length=40), nullable=False),
        sa.Column("vacancy_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=False),
        sa.Column("age", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.String(length=100), nullable=True),
        sa.Column("previous_experience", sa.Text(), nullable=True),
        sa.Column("skills", sa.Text(), nullable=True),
        sa.Column("additional_info", sa.Text(), nullable=True),
        sa.Column("resume_filename", sa.String(length=255), nullable=True),
        sa.Column("resume_storage_key", sa.String(length=255), nullable=True),
        sa.Column("resume_content_type", sa.String(length=120), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING_EMAIL_VERIFICATION",
                "SUBMITTED",
                "UNDER_REVIEW",
                "SHORTLISTED",
                "ACCEPTED",
                "REJECTED",
                "WITHDRAWN",
                name="vacancyapplicationstatus",
            ),
            nullable=False,
        ),
        sa.Column("email_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_token_hash", sa.String(length=128), nullable=True),
        sa.Column("manager_notes", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("shortlisted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("approved_user_id", sa.Integer(), nullable=True),
        sa.Column("invitation_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["vacancy_id"], ["vacancies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vacancy_applications_id", "vacancy_applications", ["id"], unique=False)
    op.create_index("ix_vacancy_applications_reference_code", "vacancy_applications", ["reference_code"], unique=True)
    op.create_index("ix_vacancy_applications_vacancy_id", "vacancy_applications", ["vacancy_id"], unique=False)
    op.create_index("ix_vacancy_applications_store_id", "vacancy_applications", ["store_id"], unique=False)
    op.create_index("ix_vacancy_applications_email", "vacancy_applications", ["email"], unique=False)
    op.create_index("ix_vacancy_applications_employee_id", "vacancy_applications", ["employee_id"], unique=False)
    op.create_index("ix_vacancy_applications_status", "vacancy_applications", ["status"], unique=False)
    op.create_index("ix_vacancy_applications_status_token_hash", "vacancy_applications", ["status_token_hash"], unique=False)
    op.create_index("ix_vacancy_applications_approved_user_id", "vacancy_applications", ["approved_user_id"], unique=False)
    op.create_index(
        "ix_uq_vacancy_app_active_email",
        "vacancy_applications",
        ["vacancy_id", "email"],
        unique=True,
        sqlite_where=sa.text("status != 'WITHDRAWN'"),
        postgresql_where=sa.text("status != 'WITHDRAWN'"),
    )

    with op.batch_alter_table("staff_email_verifications") as batch_op:
        batch_op.alter_column("registration_request_id", existing_type=sa.Integer(), nullable=True)
        batch_op.add_column(sa.Column("vacancy_application_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_staff_email_verifications_vacancy_application_id", ["vacancy_application_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_staff_email_verifications_vacancy_app_id",
            "vacancy_applications",
            ["vacancy_application_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("account_invitations") as batch_op:
        batch_op.add_column(sa.Column("vacancy_application_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_account_invitations_vacancy_application_id", ["vacancy_application_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_account_invitations_vacancy_app_id",
            "vacancy_applications",
            ["vacancy_application_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade():
    with op.batch_alter_table("account_invitations") as batch_op:
        batch_op.drop_constraint("fk_account_invitations_vacancy_app_id", type_="foreignkey")
        batch_op.drop_index("ix_account_invitations_vacancy_application_id")
        batch_op.drop_column("vacancy_application_id")

    with op.batch_alter_table("staff_email_verifications") as batch_op:
        batch_op.drop_constraint("fk_staff_email_verifications_vacancy_app_id", type_="foreignkey")
        batch_op.drop_index("ix_staff_email_verifications_vacancy_application_id")
        batch_op.drop_column("vacancy_application_id")
        batch_op.alter_column("registration_request_id", existing_type=sa.Integer(), nullable=False)

    op.drop_table("vacancy_applications")
    op.drop_table("vacancies")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TYPE IF EXISTS vacancyapplicationstatus;")
        op.execute("DROP TYPE IF EXISTS vacancyemploymenttype;")
        op.execute("DROP TYPE IF EXISTS vacancystatus;")

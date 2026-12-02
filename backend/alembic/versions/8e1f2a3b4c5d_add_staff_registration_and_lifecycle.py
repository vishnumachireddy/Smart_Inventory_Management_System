"""add staff registration, email verification, delivery logs, and employee lifecycle tracking

Revision ID: 8e1f2a3b4c5d
Revises: 7d0e5f6a3b4c
Create Date: 2026-12-02
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "8e1f2a3b4c5d"
down_revision = "7d0e5f6a3b4c"
branch_labels = None
depends_on = None


def upgrade():
    # 1. Extend users table for lifecycle, session/token revocation, and staff metadata
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("phone", sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column("employee_code", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))
        batch_op.add_column(sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("deactivated_by_user_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("deactivation_reason", sa.String(length=500), nullable=True))
        batch_op.add_column(sa.Column("reactivated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("reactivated_by_user_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_users_employee_code", ["employee_code"], unique=False)
        batch_op.create_foreign_key(
            "fk_users_deactivated_by", "users", ["deactivated_by_user_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_users_reactivated_by", "users", ["reactivated_by_user_id"], ["id"], ondelete="SET NULL"
        )

    # 2. Extend store_memberships for membership history & safe store transfer
    with op.batch_alter_table("store_memberships") as batch_op:
        batch_op.add_column(sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False))
        batch_op.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_store_memberships_is_active", ["is_active"], unique=False)

    # 3. Extend audit_logs with actor_role
    with op.batch_alter_table("audit_logs") as batch_op:
        batch_op.add_column(sa.Column("actor_role", sa.String(length=40), nullable=True))

    # 4. Create staff_registration_requests
    op.create_table(
        "staff_registration_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reference_code", sa.String(length=40), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=False),
        sa.Column("age", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.String(length=100), nullable=True),
        sa.Column("additional_info", sa.Text(), nullable=True),
        sa.Column("requested_store_id", sa.Integer(), nullable=False),
        sa.Column("final_store_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING_EMAIL_VERIFICATION",
                "PENDING_MANAGER_VERIFICATION",
                "PENDING_ADMIN_APPROVAL",
                "APPROVED",
                "REJECTED",
                "EXPIRED",
                name="staffregistrationstatus",
            ),
            nullable=False,
        ),
        sa.Column("email_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("manager_verified_by_user_id", sa.Integer(), nullable=True),
        sa.Column("manager_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("manager_decision", sa.String(length=30), nullable=True),
        sa.Column("manager_notes", sa.Text(), nullable=True),
        sa.Column("admin_reviewed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("admin_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admin_override_manager", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("approved_user_id", sa.Integer(), nullable=True),
        sa.Column("invitation_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_token_hash", sa.String(length=128), nullable=True),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anonymized_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["requested_store_id"], ["stores.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["final_store_id"], ["stores.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["manager_verified_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["admin_reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_staff_registration_requests_id", "staff_registration_requests", ["id"], unique=False)
    op.create_index("ix_staff_registration_requests_reference_code", "staff_registration_requests", ["reference_code"], unique=True)
    op.create_index("ix_staff_registration_requests_email", "staff_registration_requests", ["email"], unique=False)
    op.create_index("ix_staff_registration_requests_employee_id", "staff_registration_requests", ["employee_id"], unique=False)
    op.create_index("ix_staff_registration_requests_requested_store_id", "staff_registration_requests", ["requested_store_id"], unique=False)
    op.create_index("ix_staff_registration_requests_final_store_id", "staff_registration_requests", ["final_store_id"], unique=False)
    op.create_index("ix_staff_registration_requests_status", "staff_registration_requests", ["status"], unique=False)
    op.create_index("ix_staff_registration_requests_approved_user_id", "staff_registration_requests", ["approved_user_id"], unique=False)
    op.create_index("ix_staff_registration_requests_status_token_hash", "staff_registration_requests", ["status_token_hash"], unique=False)
    op.create_index(
        "ix_uq_staff_reg_active_email",
        "staff_registration_requests",
        ["email"],
        unique=True,
        sqlite_where=sa.text(
            "status IN ('PENDING_EMAIL_VERIFICATION', 'PENDING_MANAGER_VERIFICATION', 'PENDING_ADMIN_APPROVAL', 'APPROVED')"
        ),
        postgresql_where=sa.text(
            "status IN ('PENDING_EMAIL_VERIFICATION', 'PENDING_MANAGER_VERIFICATION', 'PENDING_ADMIN_APPROVAL', 'APPROVED')"
        ),
    )

    # 5. Create staff_email_verifications
    op.create_table(
        "staff_email_verifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("registration_request_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("otp_hash", sa.String(length=128), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column("is_used", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_ip", sa.String(length=50), nullable=True),
        sa.ForeignKeyConstraint(["registration_request_id"], ["staff_registration_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_staff_email_verifications_id", "staff_email_verifications", ["id"], unique=False)
    op.create_index("ix_staff_email_verifications_registration_request_id", "staff_email_verifications", ["registration_request_id"], unique=False)
    op.create_index("ix_staff_email_verifications_email", "staff_email_verifications", ["email"], unique=False)
    op.create_index("ix_staff_email_verifications_token_hash", "staff_email_verifications", ["token_hash"], unique=True)

    # 6. Create email_delivery_logs
    op.create_table(
        "email_delivery_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column("email_type", sa.String(length=60), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column(
            "status",
            sa.Enum("PENDING", "SENT", "FAILED", name="emaildeliverystatus"),
            nullable=False,
        ),
        sa.Column("attempts", sa.Integer(), server_default="1", nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_reason", sa.String(length=500), nullable=True),
        sa.Column("related_entity_type", sa.String(length=80), nullable=True),
        sa.Column("related_entity_id", sa.String(length=80), nullable=True),
        sa.Column("triggered_by_user_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_delivery_logs_id", "email_delivery_logs", ["id"], unique=False)
    op.create_index("ix_email_delivery_logs_recipient_email", "email_delivery_logs", ["recipient_email"], unique=False)
    op.create_index("ix_email_delivery_logs_email_type", "email_delivery_logs", ["email_type"], unique=False)
    op.create_index("ix_email_delivery_logs_status", "email_delivery_logs", ["status"], unique=False)
    op.create_index("ix_email_delivery_logs_related_entity_id", "email_delivery_logs", ["related_entity_id"], unique=False)

    # 7. Link account_invitations to staff_registration_requests
    with op.batch_alter_table("account_invitations") as batch_op:
        batch_op.add_column(sa.Column("staff_request_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_account_invitations_staff_request_id", ["staff_request_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_account_invitations_staff_request_id",
            "staff_registration_requests",
            ["staff_request_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade():
    with op.batch_alter_table("account_invitations") as batch_op:
        batch_op.drop_constraint("fk_account_invitations_staff_request_id", type_="foreignkey")
        batch_op.drop_index("ix_account_invitations_staff_request_id")
        batch_op.drop_column("staff_request_id")

    op.drop_table("email_delivery_logs")
    op.drop_table("staff_email_verifications")
    op.drop_table("staff_registration_requests")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TYPE IF EXISTS emaildeliverystatus;")
        op.execute("DROP TYPE IF EXISTS staffregistrationstatus;")

    with op.batch_alter_table("audit_logs") as batch_op:
        batch_op.drop_column("actor_role")

    with op.batch_alter_table("store_memberships") as batch_op:
        batch_op.drop_index("ix_store_memberships_is_active")
        batch_op.drop_column("ended_at")
        batch_op.drop_column("started_at")
        batch_op.drop_column("is_active")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("fk_users_reactivated_by", type_="foreignkey")
        batch_op.drop_constraint("fk_users_deactivated_by", type_="foreignkey")
        batch_op.drop_index("ix_users_employee_code")
        batch_op.drop_column("reactivated_by_user_id")
        batch_op.drop_column("reactivated_at")
        batch_op.drop_column("deactivation_reason")
        batch_op.drop_column("deactivated_by_user_id")
        batch_op.drop_column("deactivated_at")
        batch_op.drop_column("token_version")
        batch_op.drop_column("employee_code")
        batch_op.drop_column("phone")

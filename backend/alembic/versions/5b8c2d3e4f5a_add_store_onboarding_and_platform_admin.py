"""add store onboarding applications, account invitations, and platform admin role

Revision ID: 5b8c2d3e4f5a
Revises: 4a7b9c1d2e3f
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '5b8c2d3e4f5a'
down_revision = '4a7b9c1d2e3f'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    # 1. Extend PostgreSQL userrole enum safely with PLATFORM_ADMIN
    if dialect == 'postgresql':
        with op.get_context().autocommit_block():
            op.execute("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'PLATFORM_ADMIN';")

    # 2. Add requires_password_setup column on users (backward compatible default false)
    op.add_column(
        'users',
        sa.Column('requires_password_setup', sa.Boolean(), server_default=sa.false(), nullable=False)
    )

    # Ensure existing Store Admin accounts are not accidentally marked as system superusers
    op.execute("UPDATE users SET is_superuser = false WHERE role = 'ADMIN';")

    # 3. Create store_applications table
    op.create_table(
        'store_applications',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reference_code', sa.String(length=40), nullable=False),
        sa.Column('store_name', sa.String(length=255), nullable=False),
        sa.Column('business_type', sa.String(length=100), nullable=False),
        sa.Column('address', sa.Text(), nullable=False),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('state', sa.String(length=100), nullable=False),
        sa.Column('country', sa.String(length=100), nullable=False),
        sa.Column('business_email', sa.String(length=255), nullable=False),
        sa.Column('business_phone', sa.String(length=50), nullable=False),
        sa.Column('owner_full_name', sa.String(length=255), nullable=False),
        sa.Column('contact_email', sa.String(length=255), nullable=False),
        sa.Column('contact_phone', sa.String(length=50), nullable=False),
        sa.Column('preferred_username', sa.String(length=100), nullable=False),
        sa.Column('additional_info', sa.Text(), nullable=True),
        sa.Column(
            'status',
            sa.Enum('PENDING', 'UNDER_REVIEW', 'INFORMATION_REQUESTED', 'APPROVED', 'REJECTED', name='onboardingstatus'),
            nullable=False,
        ),
        sa.Column('review_notes', sa.Text(), nullable=True),
        sa.Column('reviewed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('approved_store_id', sa.Integer(), nullable=True),
        sa.Column('approved_user_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['reviewed_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['approved_store_id'], ['stores.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['approved_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_store_applications_id'), 'store_applications', ['id'], unique=False)
    op.create_index(op.f('ix_store_applications_reference_code'), 'store_applications', ['reference_code'], unique=True)
    op.create_index(op.f('ix_store_applications_business_email'), 'store_applications', ['business_email'], unique=False)
    op.create_index(op.f('ix_store_applications_contact_email'), 'store_applications', ['contact_email'], unique=False)
    op.create_index(op.f('ix_store_applications_preferred_username'), 'store_applications', ['preferred_username'], unique=False)
    op.create_index(op.f('ix_store_applications_status'), 'store_applications', ['status'], unique=False)

    # 4. Create account_invitations table
    op.create_table(
        'account_invitations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('store_id', sa.Integer(), nullable=True),
        sa.Column('application_id', sa.Integer(), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('token_hash', sa.String(length=128), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_user_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['store_id'], ['stores.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['application_id'], ['store_applications.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_account_invitations_id'), 'account_invitations', ['id'], unique=False)
    op.create_index(op.f('ix_account_invitations_user_id'), 'account_invitations', ['user_id'], unique=False)
    op.create_index(op.f('ix_account_invitations_store_id'), 'account_invitations', ['store_id'], unique=False)
    op.create_index(op.f('ix_account_invitations_email'), 'account_invitations', ['email'], unique=False)
    op.create_index(op.f('ix_account_invitations_token_hash'), 'account_invitations', ['token_hash'], unique=True)


def downgrade():
    op.drop_table('account_invitations')
    op.drop_table('store_applications')
    op.drop_column('users', 'requires_password_setup')

"""unify application roles to three roles (PLATFORM_ADMIN, MANAGER, STAFF)

Revision ID: 6c9d4e5f1a2b
Revises: 5b8c2d3e4f5a
Create Date: 2026-12-01
"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '6c9d4e5f1a2b'
down_revision = '5b8c2d3e4f5a'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name

    # 1. Map all legacy Store ADMIN accounts & memberships safely to MANAGER
    # Preserves every existing user, store membership, store, product, sale, and approved application.
    op.execute("UPDATE users SET role = 'MANAGER' WHERE role = 'ADMIN';")
    op.execute("UPDATE store_memberships SET role = 'MANAGER' WHERE role = 'ADMIN';")

    # 2. Ensure no Manager/Staff keeps an accidental legacy is_superuser flag
    op.execute("UPDATE users SET is_superuser = false WHERE role != 'PLATFORM_ADMIN';")

    # 3. On PostgreSQL, replace the userrole enum cleanly so ADMIN cannot exist anymore
    if dialect == 'postgresql':
        op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT;")
        op.execute("ALTER TABLE store_memberships ALTER COLUMN role DROP DEFAULT;")
        op.execute("CREATE TYPE userrole_v3 AS ENUM ('PLATFORM_ADMIN', 'MANAGER', 'STAFF');")
        op.execute(
            "ALTER TABLE users ALTER COLUMN role TYPE userrole_v3 USING role::text::userrole_v3;"
        )
        op.execute(
            "ALTER TABLE store_memberships ALTER COLUMN role TYPE userrole_v3 USING role::text::userrole_v3;"
        )
        op.execute("DROP TYPE userrole;")
        op.execute("ALTER TYPE userrole_v3 RENAME TO userrole;")
        op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'STAFF';")
        op.execute("ALTER TABLE store_memberships ALTER COLUMN role SET DEFAULT 'STAFF';")


def downgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name
    if dialect == 'postgresql':
        op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT;")
        op.execute("ALTER TABLE store_memberships ALTER COLUMN role DROP DEFAULT;")
        op.execute("CREATE TYPE userrole_legacy AS ENUM ('ADMIN', 'MANAGER', 'STAFF', 'PLATFORM_ADMIN');")
        op.execute(
            "ALTER TABLE users ALTER COLUMN role TYPE userrole_legacy USING role::text::userrole_legacy;"
        )
        op.execute(
            "ALTER TABLE store_memberships ALTER COLUMN role TYPE userrole_legacy USING role::text::userrole_legacy;"
        )
        op.execute("DROP TYPE userrole;")
        op.execute("ALTER TYPE userrole_legacy RENAME TO userrole;")
        op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'STAFF';")
        op.execute("ALTER TABLE store_memberships ALTER COLUMN role SET DEFAULT 'STAFF';")

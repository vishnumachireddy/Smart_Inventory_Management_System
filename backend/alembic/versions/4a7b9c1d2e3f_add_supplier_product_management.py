"""add supplier and product supplier management fields

Revision ID: 4a7b9c1d2e3f
Revises: 32392e93c1c2
Create Date: 2026-11-26
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '4a7b9c1d2e3f'
down_revision = '32392e93c1c2'
branch_labels = None
depends_on = None


def upgrade():
    # 1. Add fields to suppliers table
    op.add_column('suppliers', sa.Column('alternate_phone', sa.String(50), nullable=True))
    op.add_column('suppliers', sa.Column('city', sa.String(100), nullable=True))
    op.add_column('suppliers', sa.Column('state', sa.String(100), nullable=True))
    op.add_column('suppliers', sa.Column('postal_code', sa.String(30), nullable=True))
    op.add_column('suppliers', sa.Column('website', sa.String(255), nullable=True))
    op.add_column('suppliers', sa.Column('notes', sa.Text(), nullable=True))

    # 2. Add fields to supplier_products table
    op.add_column('supplier_products', sa.Column('store_id', sa.Integer(), nullable=True))
    op.add_column('supplier_products', sa.Column('supplier_product_code', sa.String(100), nullable=True))
    op.add_column('supplier_products', sa.Column('purchase_price', sa.Numeric(12, 2), server_default='0.00', nullable=False))
    op.add_column('supplier_products', sa.Column('minimum_order_quantity', sa.Integer(), server_default='1', nullable=False))
    op.add_column('supplier_products', sa.Column('is_preferred', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('supplier_products', sa.Column('notes', sa.Text(), nullable=True))

    # 3. Populate existing rows in supplier_products with store_id from suppliers
    op.execute("""
        UPDATE supplier_products
        SET store_id = suppliers.store_id
        FROM suppliers
        WHERE supplier_products.supplier_id = suppliers.id
        AND supplier_products.store_id IS NULL;
    """)
    op.execute("""
        UPDATE supplier_products
        SET supplier_product_code = supplier_sku
        WHERE supplier_product_code IS NULL;
    """)
    op.execute("""
        UPDATE supplier_products
        SET purchase_price = last_purchase_price
        WHERE purchase_price = 0.00 AND last_purchase_price > 0;
    """)

    # 4. Make store_id not null and add foreign key & index
    op.alter_column('supplier_products', 'store_id', nullable=False)
    op.create_foreign_key(
        'fk_supplier_products_store_id',
        'supplier_products', 'stores',
        ['store_id'], ['id'],
        ondelete='CASCADE'
    )
    op.create_index(
        'ix_supplier_products_store_id',
        'supplier_products',
        ['store_id']
    )

    # 5. For each existing product, mark the first supplier as preferred if none preferred yet
    op.execute("""
        WITH ranked AS (
            SELECT id, ROW_NUMBER() OVER (PARTITION BY product_id ORDER BY id ASC) as rn
            FROM supplier_products
        )
        UPDATE supplier_products
        SET is_preferred = true
        WHERE id IN (SELECT id FROM ranked WHERE rn = 1);
    """)

    # 6. Index on product_id, is_preferred
    op.create_index(
        'ix_supplier_products_prod_preferred',
        'supplier_products',
        ['product_id', 'is_preferred']
    )


def downgrade():
    op.drop_index('ix_supplier_products_prod_preferred', table_name='supplier_products')
    op.drop_index('ix_supplier_products_store_id', table_name='supplier_products')
    op.drop_constraint('fk_supplier_products_store_id', 'supplier_products', type_='foreignkey')
    op.drop_column('supplier_products', 'notes')
    op.drop_column('supplier_products', 'is_preferred')
    op.drop_column('supplier_products', 'minimum_order_quantity')
    op.drop_column('supplier_products', 'purchase_price')
    op.drop_column('supplier_products', 'supplier_product_code')
    op.drop_column('supplier_products', 'store_id')

    op.drop_column('suppliers', 'notes')
    op.drop_column('suppliers', 'website')
    op.drop_column('suppliers', 'postal_code')
    op.drop_column('suppliers', 'state')
    op.drop_column('suppliers', 'city')
    op.drop_column('suppliers', 'alternate_phone')

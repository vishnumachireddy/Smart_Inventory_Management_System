import os
import sys
from sqlalchemy import text
from app.database.connection import engine

INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS ix_sales_store_created ON sales (store_id, created_at DESC);",
    "CREATE INDEX IF NOT EXISTS ix_sales_store_status_created ON sales (store_id, payment_status, created_at DESC);",
    "CREATE INDEX IF NOT EXISTS ix_notifications_store_unread ON notifications (store_id, is_read, id DESC);",
    "CREATE INDEX IF NOT EXISTS ix_allocations_item ON sale_batch_allocations (sale_item_id);",
    "CREATE INDEX IF NOT EXISTS ix_sale_items_sale_prod ON sale_items (sale_id, product_id);",
    "CREATE INDEX IF NOT EXISTS ix_batches_store_expiry ON stock_batches (store_id, expiry_date);",
    "CREATE INDEX IF NOT EXISTS ix_batches_store_qty_expiry ON stock_batches (store_id, current_quantity, expiry_date);"
]

def apply_indexes():
    print("Applying performance indexes to Neon PostgreSQL...")
    with engine.connect() as conn:
        for stmt in INDEX_STATEMENTS:
            print(f"Executing: {stmt}")
            conn.execute(text(stmt))
        conn.commit()
    print("All performance indexes applied successfully.")

if __name__ == "__main__":
    apply_indexes()

from typing import List, Optional
from datetime import date, datetime, timedelta
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.inventory import Inventory, StockBatch, StockMovement, BatchStatus, MovementType
from app.models.catalog import Product
from app.models.auth import Store, User
from app.schemas.inventory import StockAdjustmentCreate, StockBatchCreate


class InventoryService:
    @staticmethod
    def get_inventory_summary(db: Session, store: Store, search: Optional[str] = None) -> List[dict]:
        from collections import defaultdict
        from sqlalchemy.orm import joinedload

        query = db.query(Product).options(joinedload(Product.category)).filter(Product.store_id == store.id)
        if search:
            fmt = f"%{search}%"
            query = query.filter((Product.name.ilike(fmt)) | (Product.sku.ilike(fmt)))

        products = query.order_by(Product.name.asc()).all()
        if not products:
            return []

        # Batch-fetch all inventories for this store in a single query
        all_inventories = db.query(Inventory).filter(Inventory.store_id == store.id).all()
        inv_map = {i.product_id: i for i in all_inventories}

        # Batch-fetch all active batches for this store in a single query
        all_batches = (
            db.query(StockBatch)
            .filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0)
            .order_by(StockBatch.expiry_date.asc())
            .all()
        )
        batch_map = defaultdict(list)
        for b in all_batches:
            batch_map[b.product_id].append(b)

        results = []
        for p in products:
            inv = inv_map.get(p.id)
            q_hand = inv.quantity_on_hand if inv else 0
            q_res = inv.quantity_reserved if inv else 0
            q_dam = inv.quantity_damaged if inv else 0
            q_avail = max(0, q_hand - q_res - q_dam)

            batches = batch_map.get(p.id, [])
            nearest_expiry = batches[0].expiry_date if batches else None

            if q_avail <= 0:
                stock_status = "out_of_stock"
            elif q_avail <= p.min_stock_level:
                stock_status = "low_stock"
            else:
                stock_status = "in_stock"

            results.append({
                "product_id": p.id,
                "product_name": p.name,
                "sku": p.sku,
                "category_name": p.category.name if p.category else "Uncategorized",
                "unit": p.unit,
                "quantity_on_hand": q_hand,
                "quantity_reserved": q_res,
                "quantity_damaged": q_dam,
                "quantity_available": q_avail,
                "min_stock_level": p.min_stock_level,
                "reorder_quantity": p.reorder_quantity,
                "stock_status": stock_status,
                "total_batches": len(batches),
                "nearest_expiry_date": nearest_expiry,
                "inventory_valuation": float(q_hand * p.purchase_price)
            })
        return results

    @staticmethod
    def adjust_stock(db: Session, store: Store, adj_in: StockAdjustmentCreate, user_id: Optional[int] = None) -> StockMovement:
        product = db.query(Product).filter(Product.store_id == store.id, Product.id == adj_in.product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")

        inv = db.query(Inventory).filter(Inventory.store_id == store.id, Inventory.product_id == product.id).with_for_update().first()
        if not inv:
            inv = Inventory(store_id=store.id, product_id=product.id, quantity_on_hand=0, quantity_reserved=0, quantity_damaged=0)
            db.add(inv)
            db.flush()

        prev_qty = inv.quantity_on_hand
        new_qty = prev_qty + adj_in.quantity

        if new_qty < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Adjustment of {adj_in.quantity} would result in negative stock balance ({new_qty}). Operation rejected."
            )

        # If adjustment is negative (e.g. damage, shrinkage) and batch is specified, adjust batch too
        batch = None
        if adj_in.batch_id:
            batch = db.query(StockBatch).filter(
                StockBatch.store_id == store.id,
                StockBatch.id == adj_in.batch_id,
                StockBatch.product_id == product.id
            ).with_for_update().first()

            if not batch:
                raise HTTPException(status_code=404, detail="Specified batch not found.")

            if adj_in.quantity < 0 and batch.current_quantity + adj_in.quantity < 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot reduce batch {batch.batch_number} by {abs(adj_in.quantity)}; only {batch.current_quantity} available."
                )
            batch.current_quantity += adj_in.quantity
            if batch.current_quantity == 0:
                batch.status = BatchStatus.EXHAUSTED
            elif batch.current_quantity > 0 and batch.status == BatchStatus.EXHAUSTED:
                batch.status = BatchStatus.ACTIVE

        inv.quantity_on_hand = new_qty
        if adj_in.adjustment_type == MovementType.DAMAGE and adj_in.quantity < 0:
            inv.quantity_damaged += abs(adj_in.quantity)

        movement = StockMovement(
            store_id=store.id,
            product_id=product.id,
            batch_id=batch.id if batch else None,
            movement_type=adj_in.adjustment_type,
            quantity=adj_in.quantity,
            previous_quantity=prev_qty,
            new_quantity=new_qty,
            unit_cost=adj_in.unit_cost or float(product.purchase_price),
            reference_type="manual_adjustment",
            reference_id=adj_in.reason,
            notes=adj_in.notes or adj_in.reason,
            performed_by_user_id=user_id
        )
        db.add(movement)
        db.commit()
        movement.product = product
        movement.batch = batch
        return movement

    @staticmethod
    def get_batches(db: Session, store: Store, product_id: Optional[int] = None, filter_status: Optional[str] = None) -> List[dict]:
        from sqlalchemy.orm import joinedload
        query = db.query(StockBatch).options(joinedload(StockBatch.product)).filter(StockBatch.store_id == store.id)
        if product_id:
            query = query.filter(StockBatch.product_id == product_id)

        batches = query.order_by(StockBatch.expiry_date.asc()).all()
        today = date.today()
        results = []
        needs_commit = False

        for b in batches:
            days_left = (b.expiry_date - today).days
            is_expired = days_left < 0

            # Auto-update status if expired
            if is_expired and b.status != BatchStatus.EXPIRED:
                b.status = BatchStatus.EXPIRED
                needs_commit = True

            if filter_status == "expiring_soon" and (days_left < 0 or days_left > 30):
                continue
            if filter_status == "expired" and not is_expired:
                continue

            results.append({
                "id": b.id,
                "store_id": b.store_id,
                "product_id": b.product_id,
                "product_name": b.product.name if b.product else "Unknown",
                "product_sku": b.product.sku if b.product else "N/A",
                "batch_number": b.batch_number,
                "manufacturing_date": b.manufacturing_date,
                "expiry_date": b.expiry_date,
                "received_quantity": b.received_quantity,
                "current_quantity": b.current_quantity,
                "purchase_cost": float(b.purchase_cost),
                "status": b.status,
                "days_until_expiry": days_left,
                "is_expired": is_expired,
                "created_at": b.created_at
            })

        if needs_commit:
            db.commit()

        return results

    @staticmethod
    def get_stock_movements(db: Session, store: Store, product_id: Optional[int] = None, limit: int = 100) -> List[dict]:
        from sqlalchemy.orm import joinedload
        query = (
            db.query(StockMovement)
            .options(
                joinedload(StockMovement.product),
                joinedload(StockMovement.batch),
                joinedload(StockMovement.performer)
            )
            .filter(StockMovement.store_id == store.id)
        )
        if product_id:
            query = query.filter(StockMovement.product_id == product_id)

        movements = query.order_by(StockMovement.id.desc()).limit(limit).all()
        results = []
        for m in movements:
            performer_name = m.performer.full_name if m.performer else "System"
            results.append({
                "id": m.id,
                "store_id": m.store_id,
                "product_id": m.product_id,
                "product_name": m.product.name if m.product else "Unknown",
                "product_sku": m.product.sku if m.product else "N/A",
                "batch_id": m.batch_id,
                "batch_number": m.batch.batch_number if m.batch else None,
                "movement_type": m.movement_type,
                "quantity": m.quantity,
                "previous_quantity": m.previous_quantity,
                "new_quantity": m.new_quantity,
                "unit_cost": float(m.unit_cost),
                "reference_type": m.reference_type,
                "reference_id": m.reference_id,
                "notes": m.notes,
                "performed_by_name": performer_name,
                "created_at": m.created_at
            })
        return results

from typing import List, Optional, Dict
from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.models.intelligence import Notification, NotificationType, NotificationPriority
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch, BatchStatus
from app.models.purchase import PurchaseOrder, PurchaseOrderStatus
from app.models.auth import Store

# In-memory throttle tracker to avoid redundant sync scans
_last_sync_times: Dict[int, datetime] = {}


class NotificationService:
    @staticmethod
    def sync_alerts(db: Session, store: Store, force: bool = False) -> None:
        """
        Scans inventory and batches to create smart alerts with batch deduplication.
        Throttled to at most once per 5 minutes per store unless force=True.
        """
        now = datetime.now(timezone.utc)
        last_sync = _last_sync_times.get(store.id)
        if not force and last_sync and (now - last_sync).total_seconds() < 300:
            return

        today = date.today()
        products = db.query(Product).filter(Product.store_id == store.id, Product.status == "active").all()
        prod_map = {p.id: p for p in products}

        # Pre-fetch all active unread notification keys for this store in a SINGLE query
        existing_records = (
            db.query(Notification.type, Notification.reference_type, Notification.reference_id)
            .filter(Notification.store_id == store.id, Notification.is_read == False)
            .all()
        )
        existing_keys = {(r[0], r[1], str(r[2])) for r in existing_records}
        new_alerts = []

        # 1. Low stock & Out of stock alerts
        inventories = db.query(Inventory).filter(Inventory.store_id == store.id).all()
        for inv in inventories:
            p = prod_map.get(inv.product_id)
            if not p:
                continue

            avail = inv.quantity_available
            if avail == 0:
                key = (NotificationType.OUT_OF_STOCK, "product", str(p.id))
                if key not in existing_keys:
                    new_alerts.append(
                        Notification(
                            store_id=store.id,
                            type=NotificationType.OUT_OF_STOCK,
                            priority=NotificationPriority.URGENT,
                            title=f"Out of Stock: {p.name}",
                            message=f"{p.name} (SKU: {p.sku}) has reached zero stock.",
                            reference_type="product",
                            reference_id=str(p.id)
                        )
                    )
                    existing_keys.add(key)
            elif avail <= p.min_stock_level:
                key = (NotificationType.LOW_STOCK, "product", str(p.id))
                if key not in existing_keys:
                    new_alerts.append(
                        Notification(
                            store_id=store.id,
                            type=NotificationType.LOW_STOCK,
                            priority=NotificationPriority.HIGH,
                            title=f"Low Stock Alert: {p.name}",
                            message=f"{p.name} is low on stock ({avail} {p.unit} remaining, minimum threshold is {p.min_stock_level}).",
                            reference_type="product",
                            reference_id=str(p.id)
                        )
                    )
                    existing_keys.add(key)

        # 2. Expiry alerts
        batches = db.query(StockBatch).filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0).all()
        for b in batches:
            p = prod_map.get(b.product_id)
            prod_name = p.name if p else "Item"
            days_left = (b.expiry_date - today).days

            if days_left < 0:
                key = (NotificationType.EXPIRED, "batch", str(b.id))
                if key not in existing_keys:
                    new_alerts.append(
                        Notification(
                            store_id=store.id,
                            type=NotificationType.EXPIRED,
                            priority=NotificationPriority.URGENT,
                            title=f"Expired Batch: {prod_name}",
                            message=f"Batch {b.batch_number} of {prod_name} expired on {b.expiry_date}. Current stock: {b.current_quantity}.",
                            reference_type="batch",
                            reference_id=str(b.id)
                        )
                    )
                    existing_keys.add(key)
            elif days_left <= 30:
                key = (NotificationType.EXPIRING_SOON, "batch", str(b.id))
                if key not in existing_keys:
                    new_alerts.append(
                        Notification(
                            store_id=store.id,
                            type=NotificationType.EXPIRING_SOON,
                            priority=NotificationPriority.MEDIUM if days_left > 10 else NotificationPriority.HIGH,
                            title=f"Near Expiry: {prod_name}",
                            message=f"Batch {b.batch_number} of {prod_name} expires in {days_left} days ({b.expiry_date}). Quantity: {b.current_quantity}.",
                            reference_type="batch",
                            reference_id=str(b.id)
                        )
                    )
                    existing_keys.add(key)

        if new_alerts:
            db.add_all(new_alerts)
            db.commit()

        _last_sync_times[store.id] = now

    @staticmethod
    def get_notifications(db: Session, store: Store, unread_only: bool = False, limit: int = 50, sync: bool = False) -> List[Notification]:
        if sync:
            NotificationService.sync_alerts(db, store)

        query = db.query(Notification).filter(Notification.store_id == store.id)
        if unread_only:
            query = query.filter(Notification.is_read == False)
        return query.order_by(Notification.id.desc()).limit(limit).all()

    @staticmethod
    def mark_as_read(db: Session, store: Store, notification_id: int) -> bool:
        alert = db.query(Notification).filter(Notification.store_id == store.id, Notification.id == notification_id).first()
        if alert:
            alert.is_read = True
            alert.read_at = datetime.now(timezone.utc)
            db.commit()
            return True
        return False

    @staticmethod
    def mark_all_as_read(db: Session, store: Store) -> int:
        count = (
            db.query(Notification)
            .filter(Notification.store_id == store.id, Notification.is_read == False)
            .update({"is_read": True, "read_at": datetime.now(timezone.utc)})
        )
        db.commit()
        return count

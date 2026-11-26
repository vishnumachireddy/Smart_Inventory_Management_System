from typing import List, Optional
from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.models.intelligence import Notification, NotificationType, NotificationPriority
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch, BatchStatus
from app.models.purchase import PurchaseOrder, PurchaseOrderStatus
from app.models.auth import Store


class NotificationService:
    @staticmethod
    def sync_alerts(db: Session, store: Store) -> None:
        """
        Scans inventory, batches, and orders to create or update smart alerts.
        """
        today = date.today()
        products = db.query(Product).filter(Product.store_id == store.id, Product.status == "active").all()
        prod_map = {p.id: p for p in products}

        # 1. Low stock & Out of stock alerts
        inventories = db.query(Inventory).filter(Inventory.store_id == store.id).all()
        for inv in inventories:
            p = prod_map.get(inv.product_id)
            if not p:
                continue

            avail = inv.quantity_available
            if avail == 0:
                # Check if unread alert already exists
                existing = db.query(Notification).filter(
                    Notification.store_id == store.id,
                    Notification.type == NotificationType.OUT_OF_STOCK,
                    Notification.reference_type == "product",
                    Notification.reference_id == str(p.id),
                    Notification.is_read == False
                ).first()
                if not existing:
                    alert = Notification(
                        store_id=store.id,
                        type=NotificationType.OUT_OF_STOCK,
                        priority=NotificationPriority.URGENT,
                        title=f"Out of Stock: {p.name}",
                        message=f"{p.name} (SKU: {p.sku}) has reached zero stock.",
                        reference_type="product",
                        reference_id=str(p.id)
                    )
                    db.add(alert)
            elif avail <= p.min_stock_level:
                existing = db.query(Notification).filter(
                    Notification.store_id == store.id,
                    Notification.type == NotificationType.LOW_STOCK,
                    Notification.reference_type == "product",
                    Notification.reference_id == str(p.id),
                    Notification.is_read == False
                ).first()
                if not existing:
                    alert = Notification(
                        store_id=store.id,
                        type=NotificationType.LOW_STOCK,
                        priority=NotificationPriority.HIGH,
                        title=f"Low Stock Alert: {p.name}",
                        message=f"{p.name} is low on stock ({avail} {p.unit} remaining, minimum threshold is {p.min_stock_level}).",
                        reference_type="product",
                        reference_id=str(p.id)
                    )
                    db.add(alert)

        # 2. Expiry alerts
        batches = db.query(StockBatch).filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0).all()
        for b in batches:
            p = prod_map.get(b.product_id)
            prod_name = p.name if p else "Item"
            days_left = (b.expiry_date - today).days

            if days_left < 0:
                existing = db.query(Notification).filter(
                    Notification.store_id == store.id,
                    Notification.type == NotificationType.EXPIRED,
                    Notification.reference_type == "batch",
                    Notification.reference_id == str(b.id),
                    Notification.is_read == False
                ).first()
                if not existing:
                    alert = Notification(
                        store_id=store.id,
                        type=NotificationType.EXPIRED,
                        priority=NotificationPriority.URGENT,
                        title=f"Expired Batch: {prod_name}",
                        message=f"Batch {b.batch_number} of {prod_name} expired on {b.expiry_date}. Current stock: {b.current_quantity}.",
                        reference_type="batch",
                        reference_id=str(b.id)
                    )
                    db.add(alert)
            elif days_left <= 30:
                existing = db.query(Notification).filter(
                    Notification.store_id == store.id,
                    Notification.type == NotificationType.EXPIRING_SOON,
                    Notification.reference_type == "batch",
                    Notification.reference_id == str(b.id),
                    Notification.is_read == False
                ).first()
                if not existing:
                    alert = Notification(
                        store_id=store.id,
                        type=NotificationType.EXPIRING_SOON,
                        priority=NotificationPriority.MEDIUM if days_left > 10 else NotificationPriority.HIGH,
                        title=f"Near Expiry: {prod_name}",
                        message=f"Batch {b.batch_number} of {prod_name} expires in {days_left} days ({b.expiry_date}). Quantity: {b.current_quantity}.",
                        reference_type="batch",
                        reference_id=str(b.id)
                    )
                    db.add(alert)

        db.commit()

    @staticmethod
    def get_notifications(db: Session, store: Store, unread_only: bool = False, limit: int = 50) -> List[Notification]:
        # Sync latest alerts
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

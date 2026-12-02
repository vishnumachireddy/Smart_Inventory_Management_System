from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_any_role, require_manager
from app.models.auth import User, Store
from app.schemas.dashboard import (
    DashboardMetricsResponse,
    SalesOverviewPoint,
    CategorySalesPoint,
    TopProductPoint,
)
from app.schemas.intelligence import NotificationResponse
from app.services.analytics_service import AnalyticsService
from app.services.notification_service import NotificationService

router = APIRouter(prefix="", tags=["Dashboard, Analytics & Notifications"])


@router.get("/dashboard/staff-summary")
def get_staff_summary(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db)
):
    """Operational metrics tailored for Staff Portal (no cost valuation or profit margin exposure)."""
    from datetime import date, datetime, timedelta, timezone
    from sqlalchemy import func
    from app.models.catalog import Product, ProductStatus
    from app.models.inventory import Inventory, StockBatch
    from app.models.sales import Sale, PaymentStatus

    today = date.today()
    today_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)

    active_products = db.query(func.count(Product.id)).filter(
        Product.store_id == store.id, Product.status == ProductStatus.ACTIVE
    ).scalar() or 0

    qty_avail = Inventory.quantity_on_hand - Inventory.quantity_reserved - Inventory.quantity_damaged
    inv_stats = (
        db.query(
            func.count().filter(qty_avail <= 0),
            func.count().filter(qty_avail > 0, qty_avail <= Product.min_stock_level),
        )
        .select_from(Inventory)
        .join(Product, Inventory.product_id == Product.id)
        .filter(Inventory.store_id == store.id, Product.status == ProductStatus.ACTIVE)
        .one()
    )

    expiring_soon = db.query(func.count(StockBatch.id)).filter(
        StockBatch.store_id == store.id,
        StockBatch.current_quantity > 0,
        StockBatch.expiry_date >= today,
        StockBatch.expiry_date <= today + timedelta(days=30),
    ).scalar() or 0

    store_sales_today = db.query(func.count(Sale.id)).filter(
        Sale.store_id == store.id,
        Sale.payment_status == PaymentStatus.PAID,
        Sale.created_at >= today_start,
    ).scalar() or 0

    my_sales_today = db.query(func.count(Sale.id)).filter(
        Sale.store_id == store.id,
        Sale.cashier_user_id == current_user.id,
        Sale.payment_status == PaymentStatus.PAID,
        Sale.created_at >= today_start,
    ).scalar() or 0

    return {
        "active_products_count": int(active_products),
        "out_of_stock_count": int(inv_stats[0] or 0),
        "low_stock_count": int(inv_stats[1] or 0),
        "expiring_soon_count": int(expiring_soon),
        "store_sales_today_count": int(store_sales_today),
        "my_sales_today_count": int(my_sales_today),
    }


@router.get("/dashboard/metrics", response_model=DashboardMetricsResponse)
def get_metrics(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"metrics:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = AnalyticsService.get_dashboard_metrics(db, store)
    backend_cache.set(cache_key, data, ttl=15.0, store_id=store.id)
    return data


@router.get("/dashboard/sales-trend", response_model=List[SalesOverviewPoint])
def get_sales_trend(
    days: int = Query(14, ge=7, le=90),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"trend:{store.id}:{days}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = AnalyticsService.get_sales_overview_trend(db, store, days=days)
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data


@router.get("/dashboard/category-sales", response_model=List[CategorySalesPoint])
def get_category_sales(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"cat_sales:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = AnalyticsService.get_sales_by_category(db, store)
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data


@router.get("/dashboard/top-products", response_model=List[TopProductPoint])
def get_top_products(
    limit: int = Query(5, ge=1, le=20),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"top_prod:{store.id}:{limit}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = AnalyticsService.get_top_selling_products(db, store, limit=limit)
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data


@router.get("/reports/export-csv")
def export_csv_report(
    type: str = Query(..., description="inventory, sales, batches"),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    csv_data = AnalyticsService.generate_csv_report(db, store, type)
    filename = f"stocksense_{type}_report_{store.code}.csv"
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/notifications", response_model=List[NotificationResponse])
def get_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    sync: bool = Query(False),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return NotificationService.get_notifications(db, store, unread_only=unread_only, limit=limit, sync=sync)


@router.put("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    NotificationService.mark_as_read(db, store, notification_id)
    return {"message": "Notification marked as read."}


@router.put("/notifications/read-all")
def mark_all_read(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    count = NotificationService.mark_all_as_read(db, store)
    return {"message": f"Marked {count} notifications as read."}

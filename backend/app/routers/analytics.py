from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_any_role, require_manager_or_admin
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


@router.get("/dashboard/metrics", response_model=DashboardMetricsResponse)
def get_metrics(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return AnalyticsService.get_dashboard_metrics(db, store)


@router.get("/dashboard/sales-trend", response_model=List[SalesOverviewPoint])
def get_sales_trend(
    days: int = Query(14, ge=7, le=90),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return AnalyticsService.get_sales_overview_trend(db, store, days=days)


@router.get("/dashboard/category-sales", response_model=List[CategorySalesPoint])
def get_category_sales(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return AnalyticsService.get_sales_by_category(db, store)


@router.get("/dashboard/top-products", response_model=List[TopProductPoint])
def get_top_products(
    limit: int = Query(5, ge=1, le=20),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return AnalyticsService.get_top_selling_products(db, store, limit=limit)


@router.get("/reports/export-csv")
def export_csv_report(
    type: str = Query(..., description="inventory, sales, batches"),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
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
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return NotificationService.get_notifications(db, store, unread_only=unread_only, limit=limit)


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

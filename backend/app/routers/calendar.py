from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager
from app.models.auth import User, Store
from app.schemas.calendar import MonthlyActivityResponse, DailyActivityDetailResponse
from app.services.calendar_service import CalendarService

router = APIRouter(prefix="/inventory/activity-calendar", tags=["Inventory Activity Calendar"])


@router.get("", response_model=MonthlyActivityResponse)
def get_monthly_activity(
    year: Optional[int] = Query(None, description="Calendar Year (e.g. 2026)"),
    month: Optional[int] = Query(None, ge=1, le=12, description="Calendar Month (1-12)"),
    category_id: Optional[int] = Query(None, description="Filter by Category ID"),
    product_id: Optional[int] = Query(None, description="Filter by Product ID"),
    activity_type: Optional[str] = Query(None, description="Filter by activity: all, sales, receiving, expired, adjustments"),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """
    Returns monthly daily inventory activity with accurate historical ledger reconstruction:
    Opening stock, units received, units sold, units expired/damaged, adjustments, closing stock,
    inventory valuation, and health status (healthy, warning, critical, no_activity).
    """
    today = date.today()
    target_year = year if year is not None else today.year
    target_month = month if month is not None else today.month

    from app.core.cache import backend_cache
    cache_key = f"cal:{store.id}:{target_year}:{target_month}:{category_id or ''}:{product_id or ''}:{activity_type or ''}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = CalendarService.get_monthly_activity(
        db=db,
        store=store,
        year=target_year,
        month=target_month,
        category_id=category_id,
        product_id=product_id,
        activity_type=activity_type
    )
    backend_cache.set(cache_key, data, ttl=60.0, store_id=store.id)
    return data


@router.get("/{target_date}", response_model=DailyActivityDetailResponse)
def get_daily_activity_detail(
    target_date: str,
    category_id: Optional[int] = Query(None, description="Filter by Category ID"),
    product_id: Optional[int] = Query(None, description="Filter by Product ID"),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    """
    Returns granular breakdown for a single date:
    - Daily summary and mathematical reconciliation formula
    - Detailed sales transactions (invoices, customer, quantity, unit price)
    - Goods receiving logs (PO number, supplier, batch number, expiry date)
    - Expiry write-offs and batches expiring on this day
    - Immutable stock movement audit ledger entries
    """
    try:
        parsed_date = datetime.strptime(target_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Expected YYYY-MM-DD (e.g. 2026-11-26)"
        )

    return CalendarService.get_daily_detail(
        db=db,
        store=store,
        target_date=parsed_date,
        category_id=category_id,
        product_id=product_id
    )

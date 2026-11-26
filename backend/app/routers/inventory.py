from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager_or_admin
from app.models.auth import User, Store
from app.schemas.inventory import (
    InventorySummaryResponse,
    StockAdjustmentCreate,
    StockMovementResponse,
    StockBatchResponse,
)
from app.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["Smart Inventory Management"])


@router.get("/summary", response_model=List[InventorySummaryResponse])
def get_inventory_summary(
    search: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return InventoryService.get_inventory_summary(db, store, search=search)


@router.post("/adjust", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def adjust_stock(
    adj_in: StockAdjustmentCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    movement = InventoryService.adjust_stock(db, store, adj_in, user_id=current_user.id)
    movements_list = InventoryService.get_stock_movements(db, store, product_id=movement.product_id, limit=1)
    return movements_list[0]


@router.get("/batches", response_model=List[StockBatchResponse])
def list_batches(
    product_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return InventoryService.get_batches(db, store, product_id=product_id, filter_status=status)


@router.get("/movements", response_model=List[StockMovementResponse])
def list_stock_movements(
    product_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return InventoryService.get_stock_movements(db, store, product_id=product_id, limit=limit)

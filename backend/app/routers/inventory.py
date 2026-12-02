from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager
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
    from app.core.cache import backend_cache
    cache_key = f"inv_summary:{store.id}:{search or ''}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = InventoryService.get_inventory_summary(db, store, search=search)
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data


@router.post("/adjust", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def adjust_stock(
    adj_in: StockAdjustmentCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    movement = InventoryService.adjust_stock(db, store, adj_in, user_id=current_user.id)
    backend_cache.invalidate_store(store.id)
    p = getattr(movement, "product", None)
    b = getattr(movement, "batch", None)
    return {
        "id": movement.id,
        "store_id": movement.store_id,
        "product_id": movement.product_id,
        "product_name": p.name if p else "Product",
        "product_sku": p.sku if p else "SKU",
        "batch_id": movement.batch_id,
        "batch_number": b.batch_number if b else None,
        "movement_type": movement.movement_type,
        "quantity": movement.quantity,
        "previous_quantity": movement.previous_quantity,
        "new_quantity": movement.new_quantity,
        "unit_cost": float(movement.unit_cost),
        "reference_type": movement.reference_type,
        "reference_id": movement.reference_id,
        "notes": movement.notes,
        "performed_by_name": current_user.full_name or "Staff",
        "created_at": movement.created_at
    }


@router.get("/batches", response_model=List[StockBatchResponse])
def list_batches(
    product_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"batches:{store.id}:{product_id}:{status}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = InventoryService.get_batches(db, store, product_id=product_id, filter_status=status)
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data


@router.get("/movements", response_model=List[StockMovementResponse])
def list_stock_movements(
    product_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"movements:{store.id}:{product_id}:{limit}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = InventoryService.get_stock_movements(db, store, product_id=product_id, limit=limit)
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data

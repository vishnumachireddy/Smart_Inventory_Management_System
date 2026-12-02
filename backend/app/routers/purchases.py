from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload, selectinload
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager
from app.models.auth import User, Store
from app.models.purchase import PurchaseOrder, PurchaseOrderItem
from app.schemas.purchase import (
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    GoodsReceiptCreate,
    GoodsReceiptResponse,
)
from app.services.purchase_service import PurchaseService

router = APIRouter(prefix="/purchases", tags=["Purchase Management"])


def serialize_po(po: PurchaseOrder, db: Optional[Session] = None) -> dict:
    creator_name = po.created_by.full_name if getattr(po, "created_by", None) else "System"
    return {
        "id": po.id,
        "store_id": po.store_id,
        "po_number": po.po_number,
        "supplier_id": po.supplier_id,
        "supplier_name": po.supplier.name if po.supplier else "Unknown",
        "status": po.status,
        "subtotal": float(po.subtotal),
        "tax_amount": float(po.tax_amount),
        "total_amount": float(po.total_amount),
        "expected_delivery_date": po.expected_delivery_date,
        "notes": po.notes,
        "created_by_name": creator_name,
        "items": [
            {
                "id": i.id,
                "purchase_order_id": i.purchase_order_id,
                "product_id": i.product_id,
                "product_name": i.product.name if i.product else "Unknown",
                "product_sku": i.product.sku if i.product else "N/A",
                "quantity_ordered": i.quantity_ordered,
                "quantity_received": i.quantity_received,
                "unit_cost": float(i.unit_cost),
                "tax_rate": float(i.tax_rate),
                "total_cost": float(i.total_cost)
            }
            for i in po.items
        ],
        "created_at": po.created_at
    }


def _po_eager_query(db: Session, store_id: int):
    return (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.store_id == store_id)
        .options(
            joinedload(PurchaseOrder.supplier),
            joinedload(PurchaseOrder.created_by),
            selectinload(PurchaseOrder.items).joinedload(PurchaseOrderItem.product)
        )
    )


@router.get("/orders", response_model=List[PurchaseOrderResponse])
def list_purchase_orders(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"po_orders:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    orders = _po_eager_query(db, store.id).order_by(PurchaseOrder.id.desc()).all()
    results = [serialize_po(o) for o in orders]
    backend_cache.set(cache_key, results, ttl=30.0, store_id=store.id)
    return results


@router.post("/orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    po_in: PurchaseOrderCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    po = PurchaseService.create_purchase_order(db, store, po_in, user_id=current_user.id)
    po.created_by = current_user
    backend_cache.delete(f"po_orders:{store.id}")
    backend_cache.delete(f"suppliers:{store.id}")
    resp = serialize_po(po)
    resp["created_by_name"] = current_user.full_name
    return resp


@router.get("/orders/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(
    po_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    po = _po_eager_query(db, store.id).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found.")
    return serialize_po(po)


@router.post("/receive", response_model=GoodsReceiptResponse, status_code=status.HTTP_201_CREATED)
def receive_goods(
    gr_in: GoodsReceiptCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    receipt = PurchaseService.receive_goods(db, store, gr_in, user_id=current_user.id)
    backend_cache.invalidate_store(store.id)
    return {
        "id": receipt.id,
        "store_id": receipt.store_id,
        "purchase_order_id": receipt.purchase_order_id,
        "receipt_number": receipt.receipt_number,
        "received_date": receipt.received_date,
        "notes": receipt.notes,
        "received_by_name": current_user.full_name or "Staff",
        "created_at": receipt.created_at
    }

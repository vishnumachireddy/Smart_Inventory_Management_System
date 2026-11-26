from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager_or_admin
from app.models.auth import User, Store
from app.models.purchase import PurchaseOrder
from app.schemas.purchase import (
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    GoodsReceiptCreate,
    GoodsReceiptResponse,
)
from app.services.purchase_service import PurchaseService

router = APIRouter(prefix="/purchases", tags=["Purchase Management"])


def serialize_po(po: PurchaseOrder, db: Session) -> dict:
    creator = db.query(User).filter(User.id == po.created_by_user_id).first() if po.created_by_user_id else None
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
        "created_by_name": creator.full_name if creator else "System",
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


@router.get("/orders", response_model=List[PurchaseOrderResponse])
def list_purchase_orders(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    orders = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store.id).order_by(PurchaseOrder.id.desc()).all()
    return [serialize_po(o, db) for o in orders]


@router.post("/orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    po_in: PurchaseOrderCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    po = PurchaseService.create_purchase_order(db, store, po_in, user_id=current_user.id)
    return serialize_po(po, db)


@router.get("/orders/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(
    po_id: int,
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store.id, PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found.")
    return serialize_po(po, db)


@router.post("/receive", response_model=GoodsReceiptResponse, status_code=status.HTTP_201_CREATED)
def receive_goods(
    gr_in: GoodsReceiptCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    receipt = PurchaseService.receive_goods(db, store, gr_in, user_id=current_user.id)
    receiver = db.query(User).filter(User.id == receipt.received_by_user_id).first() if receipt.received_by_user_id else None
    return {
        "id": receipt.id,
        "store_id": receipt.store_id,
        "purchase_order_id": receipt.purchase_order_id,
        "receipt_number": receipt.receipt_number,
        "received_date": receipt.received_date,
        "notes": receipt.notes,
        "received_by_name": receiver.full_name if receiver else "Staff",
        "created_at": receipt.created_at
    }

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload, selectinload
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_any_role, require_manager
from app.models.auth import User, Store
from app.models.sales import Sale, SaleItem, SaleBatchAllocation, SaleReturn
from app.schemas.sales import (
    CheckoutRequest,
    SaleResponse,
    SaleReturnRequest,
    SaleReturnResponse,
)
from app.services.sales_service import SalesService

router = APIRouter(prefix="/sales", tags=["Sales & Billing"])


def serialize_sale(sale: Sale, db: Optional[Session] = None) -> dict:
    cashier_name = sale.cashier.full_name if getattr(sale, "cashier", None) else "Self-Checkout"
    return {
        "id": sale.id,
        "store_id": sale.store_id,
        "invoice_number": sale.invoice_number,
        "customer_name": sale.customer_name,
        "customer_phone": sale.customer_phone,
        "subtotal": float(sale.subtotal),
        "discount_amount": float(sale.discount_amount),
        "tax_amount": float(sale.tax_amount),
        "total_amount": float(sale.total_amount),
        "total_cost_amount": float(sale.total_cost_amount),
        "gross_profit": float(sale.total_amount - sale.tax_amount - sale.total_cost_amount),
        "payment_method": sale.payment_method,
        "payment_status": sale.payment_status,
        "cashier_name": cashier_name,
        "notes": sale.notes,
        "items": [
            {
                "id": i.id,
                "product_id": i.product_id,
                "product_name": i.product.name if i.product else "Item",
                "product_sku": i.product.sku if i.product else "N/A",
                "quantity": i.quantity,
                "unit_price": float(i.unit_price),
                "discount": float(i.discount),
                "tax_amount": float(i.tax_amount),
                "total_price": float(i.total_price),
                "cost_price": float(i.cost_price),
                "batch_allocations": [
                    {
                        "batch_id": b.batch_id,
                        "batch_number": b.batch.batch_number if b.batch else "Batch",
                        "quantity": b.quantity,
                        "unit_cost": float(b.unit_cost)
                    }
                    for b in i.batch_allocations
                ]
            }
            for i in sale.items
        ],
        "created_at": sale.created_at
    }


def _sales_eager_query(db: Session, store_id: int):
    return (
        db.query(Sale)
        .filter(Sale.store_id == store_id)
        .options(
            joinedload(Sale.cashier),
            selectinload(Sale.items).joinedload(SaleItem.product),
            selectinload(Sale.items).selectinload(SaleItem.batch_allocations).joinedload(SaleBatchAllocation.batch)
        )
    )


@router.post("/checkout", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
def checkout(
    checkout_in: CheckoutRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    sale = SalesService.process_checkout(db, store, checkout_in, cashier_id=current_user.id)
    # Invalidate cache for this store across sales and inventory
    backend_cache.invalidate_store(store.id)
    sale.cashier = current_user
    return serialize_sale(sale)


@router.get("", response_model=List[SaleResponse])
def list_sales(
    limit: int = 50,
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"sales:{store.id}:{limit}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    sales = _sales_eager_query(db, store.id).order_by(Sale.id.desc()).limit(limit).all()
    results = [serialize_sale(s) for s in sales]
    backend_cache.set(cache_key, results, ttl=30.0, store_id=store.id)
    return results


@router.get("/{sale_id}", response_model=SaleResponse)
def get_sale(
    sale_id: int,
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    sale = _sales_eager_query(db, store.id).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale transaction not found.")
    return serialize_sale(sale)


@router.post("/returns", response_model=SaleReturnResponse, status_code=status.HTTP_201_CREATED)
def process_return(
    return_in: SaleReturnRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    ret = SalesService.process_return(db, store, return_in, user_id=current_user.id)
    processor = db.query(User).filter(User.id == ret.processed_by_user_id).first() if ret.processed_by_user_id else None
    return {
        "id": ret.id,
        "store_id": ret.store_id,
        "sale_id": ret.sale_id,
        "return_number": ret.return_number,
        "return_reason": ret.return_reason,
        "refund_amount": float(ret.refund_amount),
        "processed_by_name": processor.full_name if processor else "Staff",
        "notes": ret.notes,
        "created_at": ret.created_at
    }

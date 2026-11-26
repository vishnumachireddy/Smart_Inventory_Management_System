from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager_or_admin
from app.models.auth import User, Store
from app.schemas.supplier import (
    SupplierCreate,
    SupplierResponse,
    SupplierProductCreate,
    SupplierProductResponse,
)
from app.services.purchase_service import PurchaseService

router = APIRouter(prefix="/suppliers", tags=["Supplier Management"])


@router.get("", response_model=List[SupplierResponse])
def list_suppliers(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return PurchaseService.get_suppliers(db, store)


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(
    sup_in: SupplierCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    supplier = PurchaseService.create_supplier(db, store, sup_in)
    return {
        "id": supplier.id,
        "store_id": supplier.store_id,
        "name": supplier.name,
        "contact_person": supplier.contact_person,
        "email": supplier.email,
        "phone": supplier.phone,
        "address": supplier.address,
        "tax_id": supplier.tax_id,
        "status": supplier.status,
        "total_orders_count": 0,
        "total_purchased_value": 0.0,
        "products_supplied_count": 0,
        "created_at": supplier.created_at
    }


@router.post("/{supplier_id}/products", response_model=SupplierProductResponse, status_code=status.HTTP_201_CREATED)
def link_supplier_product(
    supplier_id: int,
    sp_in: SupplierProductCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    sp = PurchaseService.link_supplier_product(db, supplier_id, sp_in)
    return {
        "id": sp.id,
        "supplier_id": sp.supplier_id,
        "product_id": sp.product_id,
        "product_name": sp.product.name if sp.product else "Product",
        "product_sku": sp.product.sku if sp.product else "SKU",
        "supplier_sku": sp.supplier_sku,
        "lead_time_days": sp.lead_time_days,
        "last_purchase_price": float(sp.last_purchase_price),
        "created_at": sp.created_at
    }

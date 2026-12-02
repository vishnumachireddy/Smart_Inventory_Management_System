from typing import List, Optional
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager
from app.models.auth import User, Store
from app.schemas.supplier import (
    SupplierCreate,
    SupplierUpdate,
    SupplierResponse,
    SupplierDetailResponse,
    SupplierProductCreate,
    SupplierProductUpdate,
    SupplierProductResponse,
)
from app.services.purchase_service import PurchaseService

router = APIRouter(prefix="/suppliers", tags=["Supplier Management"])


@router.get("", response_model=List[SupplierResponse])
def list_suppliers(
    search: Optional[str] = Query(None, description="Search by company, contact, phone or email"),
    status: Optional[str] = Query(None, description="Filter by active or inactive status"),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    if not search and not status:
        cache_key = f"suppliers:{store.id}"
        cached = backend_cache.get(cache_key)
        if cached is not None:
            return cached

    data = PurchaseService.get_suppliers(db, store, search=search, status_filter=status)
    if not search and not status:
        from app.core.cache import backend_cache
        backend_cache.set(f"suppliers:{store.id}", data, ttl=60.0, store_id=store.id)
    return data


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(
    sup_in: SupplierCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    supplier = PurchaseService.create_supplier(db, store, sup_in)
    return {
        "id": supplier.id,
        "store_id": supplier.store_id,
        "name": supplier.name,
        "contact_person": supplier.contact_person,
        "phone": supplier.phone,
        "email": supplier.email,
        "alternate_phone": supplier.alternate_phone,
        "address": supplier.address,
        "city": supplier.city,
        "state": supplier.state,
        "postal_code": supplier.postal_code,
        "tax_id": supplier.tax_id,
        "website": supplier.website,
        "notes": supplier.notes,
        "status": supplier.status,
        "total_orders_count": 0,
        "pending_orders_count": 0,
        "total_purchased_value": 0.0,
        "products_supplied_count": 0,
        "last_purchase_date": None,
        "created_at": supplier.created_at
    }


@router.get("/{supplier_id}", response_model=SupplierDetailResponse)
def get_supplier(
    supplier_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    return PurchaseService.get_supplier_detail(db, store, supplier_id)


@router.put("/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: int,
    sup_in: SupplierUpdate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    supplier = PurchaseService.update_supplier(db, store, supplier_id, sup_in)
    return {
        "id": supplier.id,
        "store_id": supplier.store_id,
        "name": supplier.name,
        "contact_person": supplier.contact_person,
        "phone": supplier.phone,
        "email": supplier.email,
        "alternate_phone": supplier.alternate_phone,
        "address": supplier.address,
        "city": supplier.city,
        "state": supplier.state,
        "postal_code": supplier.postal_code,
        "tax_id": supplier.tax_id,
        "website": supplier.website,
        "notes": supplier.notes,
        "status": supplier.status,
        "total_orders_count": 0,
        "pending_orders_count": 0,
        "total_purchased_value": 0.0,
        "products_supplied_count": len(supplier.supplier_products),
        "last_purchase_date": None,
        "created_at": supplier.created_at
    }


@router.delete("/{supplier_id}")
def delete_supplier(
    supplier_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    return PurchaseService.delete_supplier(db, store, supplier_id)


@router.put("/{supplier_id}/restore")
def restore_supplier(
    supplier_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    return PurchaseService.restore_supplier(db, store, supplier_id)


@router.get("/{supplier_id}/products", response_model=List[SupplierProductResponse])
def get_products_supplied_by_supplier(
    supplier_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    return PurchaseService.get_products_for_supplier(db, store, supplier_id)


@router.post("/{supplier_id}/products", response_model=SupplierProductResponse, status_code=status.HTTP_201_CREATED)
def link_supplier_product(
    supplier_id: int,
    sp_in: SupplierProductCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    sp = PurchaseService.link_supplier_product(db, store, supplier_id, sp_in)
    p = sp.product
    s = sp.supplier
    return {
        "id": sp.id,
        "store_id": sp.store_id,
        "supplier_id": sp.supplier_id,
        "product_id": sp.product_id,
        "supplier_name": s.name if s else "Supplier",
        "product_name": p.name if p else "Product",
        "product_sku": p.sku if p else "SKU",
        "category_name": p.category.name if (p and p.category) else "Uncategorized",
        "unit": p.unit if p else "pcs",
        "supplier_product_code": sp.supplier_product_code or sp.supplier_sku,
        "supplier_sku": sp.supplier_sku or sp.supplier_product_code,
        "purchase_price": float(sp.purchase_price if sp.purchase_price > 0 else (sp.last_purchase_price or (p.purchase_price if p else 0.0))),
        "last_purchase_price": float(sp.last_purchase_price),
        "lead_time_days": sp.lead_time_days,
        "minimum_order_quantity": sp.minimum_order_quantity,
        "is_preferred": sp.is_preferred,
        "notes": sp.notes,
        "created_at": sp.created_at
    }


@router.put("/{supplier_id}/products/{product_id}", response_model=SupplierProductResponse)
def update_supplier_product(
    supplier_id: int,
    product_id: int,
    sp_in: SupplierProductUpdate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    sp = PurchaseService.update_supplier_product(db, store, supplier_id, product_id, sp_in)
    p = sp.product
    s = sp.supplier
    return {
        "id": sp.id,
        "store_id": sp.store_id,
        "supplier_id": sp.supplier_id,
        "product_id": sp.product_id,
        "supplier_name": s.name if s else "Supplier",
        "product_name": p.name if p else "Product",
        "product_sku": p.sku if p else "SKU",
        "category_name": p.category.name if (p and p.category) else "Uncategorized",
        "unit": p.unit if p else "pcs",
        "supplier_product_code": sp.supplier_product_code or sp.supplier_sku,
        "supplier_sku": sp.supplier_sku or sp.supplier_product_code,
        "purchase_price": float(sp.purchase_price if sp.purchase_price > 0 else (sp.last_purchase_price or (p.purchase_price if p else 0.0))),
        "last_purchase_price": float(sp.last_purchase_price),
        "lead_time_days": sp.lead_time_days,
        "minimum_order_quantity": sp.minimum_order_quantity,
        "is_preferred": sp.is_preferred,
        "notes": sp.notes,
        "created_at": sp.created_at
    }


@router.delete("/{supplier_id}/products/{product_id}")
def unlink_supplier_product(
    supplier_id: int,
    product_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    return PurchaseService.unlink_supplier_product(db, store, supplier_id, product_id)

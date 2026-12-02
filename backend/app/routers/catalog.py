from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager, require_any_role
from app.models.auth import User, Store
from app.models.catalog import Product
from app.schemas.catalog import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    ProductCreate,
    ProductUpdate,
    ProductResponse,
)
from app.schemas.supplier import (
    SupplierProductResponse,
    SupplierProductCreate,
    SupplierProductUpdate,
)
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="", tags=["Product & Category Management"])


@router.get("/categories", response_model=List[CategoryResponse])
def list_categories(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    from sqlalchemy import func
    from app.core.cache import backend_cache
    cache_key = f"categories:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    categories = CatalogService.get_categories(db, store)
    # Batch count products per category in 1 query
    prod_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.store_id == store.id)
        .group_by(Product.category_id)
        .all()
    )
    results = []
    for c in categories:
        count = prod_counts.get(c.id, 0)
        results.append({
            "id": c.id,
            "store_id": c.store_id,
            "name": c.name,
            "slug": c.slug,
            "description": c.description,
            "is_active": c.is_active,
            "product_count": count,
            "total_sales_value": 0.0,
            "created_at": c.created_at
        })
    backend_cache.set(cache_key, results, ttl=60.0, store_id=store.id)
    return results


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    cat_in: CategoryCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    c = CatalogService.create_category(db, store, cat_in)
    backend_cache.delete(f"categories:{store.id}")
    return {
        "id": c.id,
        "store_id": c.store_id,
        "name": c.name,
        "slug": c.slug,
        "description": c.description,
        "is_active": c.is_active,
        "product_count": 0,
        "total_sales_value": 0.0,
        "created_at": c.created_at
    }


@router.put("/categories/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: int,
    cat_in: CategoryUpdate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    c = CatalogService.update_category(db, store, category_id, cat_in)
    backend_cache.delete(f"categories:{store.id}")
    return {
        "id": c.id,
        "store_id": c.store_id,
        "name": c.name,
        "slug": c.slug,
        "description": c.description,
        "is_active": c.is_active,
        "product_count": len(c.products),
        "total_sales_value": 0.0,
        "created_at": c.created_at
    }


@router.delete("/categories/{category_id}")
def delete_category(
    category_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    res = CatalogService.delete_category(db, store, category_id)
    backend_cache.delete(f"categories:{store.id}")
    return res


@router.put("/categories/{category_id}/restore")
def restore_category(
    category_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    res = CatalogService.restore_category(db, store, category_id)
    backend_cache.delete(f"categories:{store.id}")
    return res


@router.get("/products", response_model=List[ProductResponse])
def list_products(
    search: Optional[str] = Query(None),
    category_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    stock: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"products:{store.id}:{search or ''}:{category_id or ''}:{status or ''}:{stock or ''}:{skip}:{limit}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = CatalogService.get_products(
        db, store, search=search, category_id=category_id,
        status_filter=status, stock_filter=stock, skip=skip, limit=limit
    )
    backend_cache.set(cache_key, data, ttl=30.0, store_id=store.id)
    return data


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    prod_in: ProductCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    product = CatalogService.create_product(db, store, prod_in, user_id=current_user.id)
    backend_cache.invalidate_store(store.id)
    cat_name = product.category.name if getattr(product, "category", None) else "Uncategorized"
    init_qty = prod_in.initial_stock or 0
    return {
        "id": product.id,
        "store_id": product.store_id,
        "category_id": product.category_id,
        "category_name": cat_name,
        "name": product.name,
        "sku": product.sku,
        "barcode": product.barcode,
        "description": product.description,
        "brand": product.brand,
        "unit": product.unit,
        "purchase_price": float(product.purchase_price),
        "selling_price": float(product.selling_price),
        "tax_percentage": float(product.tax_percentage),
        "min_stock_level": product.min_stock_level,
        "reorder_quantity": product.reorder_quantity,
        "image_url": product.image_url,
        "status": product.status,
        "quantity_on_hand": init_qty,
        "quantity_reserved": 0,
        "quantity_damaged": 0,
        "quantity_available": init_qty,
        "inventory_value": float(init_qty * product.purchase_price),
        "preferred_supplier_name": None,
        "suppliers_count": 0,
        "additional_suppliers_count": 0,
        "created_at": product.created_at
    }


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(Product.store_id == store.id, Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    products_list = CatalogService.get_products(db, store, search=product.sku, limit=1)
    return products_list[0]


@router.put("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    prod_in: ProductUpdate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    product = CatalogService.update_product(db, store, product_id, prod_in)
    backend_cache.invalidate_store(store.id)
    products_list = CatalogService.get_products(db, store, search=product.sku, limit=1)
    return products_list[0]


@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    res = CatalogService.delete_product(db, store, product_id)
    backend_cache.invalidate_store(store.id)
    return res


@router.put("/products/{product_id}/restore")
def restore_product(
    product_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    res = CatalogService.restore_product(db, store, product_id)
    backend_cache.invalidate_store(store.id)
    return res


@router.get("/products/{product_id}/suppliers", response_model=List[SupplierProductResponse])
def get_product_suppliers(
    product_id: int,
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    from app.services.purchase_service import PurchaseService
    return PurchaseService.get_suppliers_for_product(db, store, product_id)


@router.post("/products/{product_id}/suppliers", response_model=SupplierProductResponse, status_code=status.HTTP_201_CREATED)
def link_product_supplier(
    product_id: int,
    sp_in: SupplierProductCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.services.purchase_service import PurchaseService
    sp_in.product_id = product_id
    if not sp_in.supplier_id:
        raise HTTPException(status_code=400, detail="supplier_id must be provided to associate a supplier.")
    sp = PurchaseService.link_supplier_product(db, store, sp_in.supplier_id, sp_in)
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


@router.put("/products/{product_id}/suppliers/{supplier_id}", response_model=SupplierProductResponse)
def update_product_supplier(
    product_id: int,
    supplier_id: int,
    sp_in: SupplierProductUpdate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.services.purchase_service import PurchaseService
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


@router.delete("/products/{product_id}/suppliers/{supplier_id}")
def unlink_product_supplier(
    product_id: int,
    supplier_id: int,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.services.purchase_service import PurchaseService
    return PurchaseService.unlink_supplier_product(db, store, supplier_id, product_id)

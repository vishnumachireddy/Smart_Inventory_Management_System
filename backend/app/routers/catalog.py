from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_manager_or_admin, require_any_role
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
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="", tags=["Product & Category Management"])


@router.get("/categories", response_model=List[CategoryResponse])
def list_categories(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    categories = CatalogService.get_categories(db, store)
    results = []
    for c in categories:
        count = len(c.products)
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
    return results


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    cat_in: CategoryCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    c = CatalogService.create_category(db, store, cat_in)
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
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    c = CatalogService.update_category(db, store, category_id, cat_in)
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
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    CatalogService.delete_category(db, store, category_id)
    return {"message": "Category deleted successfully."}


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
    return CatalogService.get_products(
        db, store, search=search, category_id=category_id,
        status_filter=status, stock_filter=stock, skip=skip, limit=limit
    )


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    prod_in: ProductCreate,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    product = CatalogService.create_product(db, store, prod_in, user_id=current_user.id)
    products_list = CatalogService.get_products(db, store, search=product.sku, limit=1)
    return products_list[0]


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
    current_user: User = Depends(require_manager_or_admin),
    db: Session = Depends(get_db)
):
    product = CatalogService.update_product(db, store, product_id, prod_in)
    products_list = CatalogService.get_products(db, store, search=product.sku, limit=1)
    return products_list[0]

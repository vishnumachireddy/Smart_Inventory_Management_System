import re
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.catalog import Category, Product, ProductStatus
from app.models.inventory import Inventory, StockBatch, StockMovement, MovementType, BatchStatus
from app.models.auth import Store
from app.schemas.catalog import CategoryCreate, CategoryUpdate, ProductCreate, ProductUpdate
from datetime import date, datetime, timedelta, timezone


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[-\s]+", "-", text)


class CatalogService:
    @staticmethod
    def get_categories(db: Session, store: Store) -> List[Category]:
        return db.query(Category).filter(Category.store_id == store.id).order_by(Category.name.asc()).all()

    @staticmethod
    def create_category(db: Session, store: Store, cat_in: CategoryCreate) -> Category:
        slug = cat_in.slug or slugify(cat_in.name)
        existing = db.query(Category).filter(Category.store_id == store.id, Category.slug == slug).first()
        if existing:
            slug = f"{slug}-{int(datetime.now().timestamp())}"

        category = Category(
            store_id=store.id,
            name=cat_in.name,
            slug=slug,
            description=cat_in.description,
            is_active=cat_in.is_active
        )
        db.add(category)
        db.commit()
        db.refresh(category)
        return category

    @staticmethod
    def update_category(db: Session, store: Store, category_id: int, cat_in: CategoryUpdate) -> Category:
        category = db.query(Category).filter(Category.store_id == store.id, Category.id == category_id).first()
        if not category:
            raise HTTPException(status_code=404, detail="Category not found.")
        if cat_in.name is not None:
            category.name = cat_in.name
            category.slug = slugify(cat_in.name)
        if cat_in.description is not None:
            category.description = cat_in.description
        if cat_in.is_active is not None:
            category.is_active = cat_in.is_active
        db.commit()
        db.refresh(category)
        return category

    @staticmethod
    def delete_category(db: Session, store: Store, category_id: int) -> bool:
        category = db.query(Category).filter(Category.store_id == store.id, Category.id == category_id).first()
        if not category:
            raise HTTPException(status_code=404, detail="Category not found.")
        # Check if products exist in category
        product_count = db.query(Product).filter(Product.category_id == category_id).count()
        if product_count > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot delete category with {product_count} linked products. Please reassign or delete products first."
            )
        db.delete(category)
        db.commit()
        return True

    @staticmethod
    def get_products(
        db: Session,
        store: Store,
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        status_filter: Optional[str] = None,
        stock_filter: Optional[str] = None,
        skip: int = 0,
        limit: int = 50
    ) -> List[dict]:
        query = db.query(Product).filter(Product.store_id == store.id)

        if category_id:
            query = query.filter(Product.category_id == category_id)
        if status_filter:
            query = query.filter(Product.status == status_filter)
        if search:
            search_fmt = f"%{search}%"
            query = query.filter(
                (Product.name.ilike(search_fmt)) |
                (Product.sku.ilike(search_fmt)) |
                (Product.barcode.ilike(search_fmt)) |
                (Product.brand.ilike(search_fmt))
            )

        products = query.order_by(Product.id.desc()).offset(skip).limit(limit).all()

        results = []
        for p in products:
            inv = db.query(Inventory).filter(Inventory.store_id == store.id, Inventory.product_id == p.id).first()
            q_hand = inv.quantity_on_hand if inv else 0
            q_res = inv.quantity_reserved if inv else 0
            q_dam = inv.quantity_damaged if inv else 0
            q_avail = max(0, q_hand - q_res - q_dam)

            # Filtering stock status
            if stock_filter == "low_stock" and (q_avail > p.min_stock_level or q_avail == 0):
                continue
            if stock_filter == "out_of_stock" and q_avail > 0:
                continue
            if stock_filter == "in_stock" and q_avail <= p.min_stock_level:
                continue

            results.append({
                "id": p.id,
                "store_id": p.store_id,
                "category_id": p.category_id,
                "category_name": p.category.name if p.category else "Uncategorized",
                "name": p.name,
                "sku": p.sku,
                "barcode": p.barcode,
                "description": p.description,
                "brand": p.brand,
                "unit": p.unit,
                "purchase_price": float(p.purchase_price),
                "selling_price": float(p.selling_price),
                "tax_percentage": float(p.tax_percentage),
                "min_stock_level": p.min_stock_level,
                "reorder_quantity": p.reorder_quantity,
                "image_url": p.image_url,
                "status": p.status,
                "quantity_on_hand": q_hand,
                "quantity_reserved": q_res,
                "quantity_damaged": q_dam,
                "quantity_available": q_avail,
                "inventory_value": float(q_hand * p.purchase_price),
                "created_at": p.created_at
            })
        return results

    @staticmethod
    def create_product(db: Session, store: Store, prod_in: ProductCreate, user_id: Optional[int] = None) -> Product:
        # Check duplicate SKU in this store
        existing_sku = db.query(Product).filter(Product.store_id == store.id, Product.sku == prod_in.sku).first()
        if existing_sku:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A product with SKU '{prod_in.sku}' already exists in this store."
            )

        # Check category belongs to store
        cat = db.query(Category).filter(Category.store_id == store.id, Category.id == prod_in.category_id).first()
        if not cat:
            raise HTTPException(status_code=400, detail="Category not found in this store.")

        product = Product(
            store_id=store.id,
            category_id=prod_in.category_id,
            name=prod_in.name,
            sku=prod_in.sku,
            barcode=prod_in.barcode,
            description=prod_in.description,
            brand=prod_in.brand,
            unit=prod_in.unit,
            purchase_price=prod_in.purchase_price,
            selling_price=prod_in.selling_price,
            tax_percentage=prod_in.tax_percentage,
            min_stock_level=prod_in.min_stock_level,
            reorder_quantity=prod_in.reorder_quantity,
            image_url=prod_in.image_url,
            status=prod_in.status
        )
        db.add(product)
        db.flush()

        initial_qty = prod_in.initial_stock or 0

        # Initialize Inventory record
        inventory = Inventory(
            store_id=store.id,
            product_id=product.id,
            quantity_on_hand=initial_qty,
            quantity_reserved=0,
            quantity_damaged=0
        )
        db.add(inventory)

        # If initial stock is specified, create an initial batch and movement
        if initial_qty > 0:
            batch_num = prod_in.initial_batch_number or f"BATCH-INIT-{product.id}"
            expiry = prod_in.initial_expiry_date
            if expiry:
                expiry_dt = datetime.strptime(expiry, "%Y-%m-%d").date()
            else:
                expiry_dt = (datetime.now() + timedelta(days=365)).date()

            batch = StockBatch(
                store_id=store.id,
                product_id=product.id,
                batch_number=batch_num,
                manufacturing_date=date.today(),
                expiry_date=expiry_dt,
                received_quantity=initial_qty,
                current_quantity=initial_qty,
                purchase_cost=prod_in.purchase_price,
                status=BatchStatus.ACTIVE
            )
            db.add(batch)
            db.flush()

            movement = StockMovement(
                store_id=store.id,
                product_id=product.id,
                batch_id=batch.id,
                movement_type=MovementType.STOCK_IN,
                quantity=initial_qty,
                previous_quantity=0,
                new_quantity=initial_qty,
                unit_cost=prod_in.purchase_price,
                reference_type="initial_stock",
                notes="Initial stock upon product creation",
                performed_by_user_id=user_id
            )
            db.add(movement)

        db.commit()
        db.refresh(product)
        return product

    @staticmethod
    def update_product(db: Session, store: Store, product_id: int, prod_in: ProductUpdate) -> Product:
        product = db.query(Product).filter(Product.store_id == store.id, Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")

        update_data = prod_in.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(product, key, value)

        db.commit()
        db.refresh(product)
        return product

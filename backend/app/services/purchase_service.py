import time
from typing import List, Optional
from datetime import date, datetime
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, case
from app.models.supplier import Supplier, SupplierProduct, SupplierStatus
from app.models.purchase import PurchaseOrder, PurchaseOrderItem, GoodsReceipt, GoodsReceiptItem, PurchaseOrderStatus
from app.models.inventory import Inventory, StockBatch, StockMovement, MovementType, BatchStatus
from app.models.catalog import Product, Category
from app.models.auth import Store, User
from app.schemas.supplier import (
    SupplierCreate,
    SupplierUpdate,
    SupplierProductCreate,
    SupplierProductUpdate,
)
from app.schemas.purchase import PurchaseOrderCreate, GoodsReceiptCreate
from app.core.cache import backend_cache


class PurchaseService:
    @staticmethod
    def create_supplier(db: Session, store: Store, sup_in: SupplierCreate) -> Supplier:
        existing = db.query(Supplier).filter(
            Supplier.store_id == store.id,
            func.lower(Supplier.name) == func.lower(sup_in.name.strip())
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A supplier with company name '{sup_in.name}' already exists in this store."
            )

        supplier = Supplier(
            store_id=store.id,
            name=sup_in.name.strip(),
            contact_person=sup_in.contact_person.strip(),
            phone=sup_in.phone.strip(),
            email=sup_in.email,
            alternate_phone=sup_in.alternate_phone,
            address=sup_in.address,
            city=sup_in.city,
            state=sup_in.state,
            postal_code=sup_in.postal_code,
            tax_id=sup_in.tax_id,
            website=sup_in.website,
            notes=sup_in.notes,
            status=sup_in.status
        )
        db.add(supplier)
        db.commit()
        backend_cache.delete(f"suppliers:{store.id}")
        return supplier

    @staticmethod
    def get_suppliers(
        db: Session,
        store: Store,
        search: Optional[str] = None,
        status_filter: Optional[str] = None
    ) -> List[dict]:
        query = db.query(Supplier).filter(Supplier.store_id == store.id)
        if status_filter:
            query = query.filter(Supplier.status == status_filter)
        if search:
            s_term = f"%{search.strip().lower()}%"
            query = query.filter(
                func.lower(Supplier.name).like(s_term) |
                func.lower(Supplier.contact_person).like(s_term) |
                func.lower(Supplier.phone).like(s_term) |
                func.lower(func.coalesce(Supplier.email, "")).like(s_term) |
                func.lower(func.coalesce(Supplier.tax_id, "")).like(s_term)
            )
        suppliers = query.order_by(Supplier.name.asc()).all()
        if not suppliers:
            return []

        # Single consolidated aggregation query for PurchaseOrder statistics per supplier
        po_rows = (
            db.query(
                PurchaseOrder.supplier_id,
                func.count(PurchaseOrder.id),
                func.count(
                    case(
                        (PurchaseOrder.status.in_([
                            PurchaseOrderStatus.PENDING,
                            PurchaseOrderStatus.APPROVED,
                            PurchaseOrderStatus.PARTIALLY_RECEIVED
                        ]), 1),
                        else_=None
                    )
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (PurchaseOrder.status != PurchaseOrderStatus.CANCELLED, PurchaseOrder.total_amount),
                            else_=0.0
                        )
                    ),
                    0.0
                ),
                func.max(PurchaseOrder.created_at)
            )
            .filter(PurchaseOrder.store_id == store.id)
            .group_by(PurchaseOrder.supplier_id)
            .all()
        )
        po_counts = {r[0]: r[1] for r in po_rows}
        pending_counts = {r[0]: r[2] for r in po_rows}
        po_totals = {r[0]: float(r[3]) for r in po_rows}
        last_po_dates = {r[0]: r[4] for r in po_rows}

        prods_counts = dict(
            db.query(SupplierProduct.supplier_id, func.count(SupplierProduct.id))
            .filter(SupplierProduct.store_id == store.id)
            .group_by(SupplierProduct.supplier_id)
            .all()
        )

        results = []
        for s in suppliers:
            results.append({
                "id": s.id,
                "store_id": s.store_id,
                "name": s.name,
                "contact_person": s.contact_person,
                "phone": s.phone,
                "email": s.email,
                "alternate_phone": s.alternate_phone,
                "address": s.address,
                "city": s.city,
                "state": s.state,
                "postal_code": s.postal_code,
                "tax_id": s.tax_id,
                "website": s.website,
                "notes": s.notes,
                "status": s.status,
                "total_orders_count": po_counts.get(s.id, 0),
                "pending_orders_count": pending_counts.get(s.id, 0),
                "total_purchased_value": float(po_totals.get(s.id) or 0.0),
                "products_supplied_count": prods_counts.get(s.id, 0),
                "last_purchase_date": last_po_dates.get(s.id).date() if last_po_dates.get(s.id) else None,
                "created_at": s.created_at
            })
        return results

    @staticmethod
    def get_supplier_detail(db: Session, store: Store, supplier_id: int) -> dict:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        # Linked products with product & category details
        sp_rows = (
            db.query(SupplierProduct)
            .options(joinedload(SupplierProduct.product).joinedload(Product.category))
            .filter(SupplierProduct.supplier_id == supplier.id, SupplierProduct.store_id == store.id)
            .all()
        )
        products_data = []
        for sp in sp_rows:
            p = sp.product
            products_data.append({
                "id": sp.id,
                "store_id": sp.store_id,
                "supplier_id": sp.supplier_id,
                "product_id": sp.product_id,
                "supplier_name": supplier.name,
                "product_name": p.name if p else "Unknown",
                "product_sku": p.sku if p else "N/A",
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
                "created_at": sp.created_at,
            })

        # Recent purchase orders
        pos = (
            db.query(PurchaseOrder)
            .filter(PurchaseOrder.store_id == store.id, PurchaseOrder.supplier_id == supplier.id)
            .order_by(PurchaseOrder.id.desc())
            .limit(10)
            .all()
        )
        orders_data = [
            {
                "id": o.id,
                "po_number": o.po_number,
                "status": o.status,
                "total_amount": float(o.total_amount),
                "expected_delivery_date": o.expected_delivery_date,
                "created_at": o.created_at
            }
            for o in pos
        ]

        total_orders = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store.id, PurchaseOrder.supplier_id == supplier.id).count()
        pending_orders = db.query(PurchaseOrder).filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.supplier_id == supplier.id,
            PurchaseOrder.status.in_([
                PurchaseOrderStatus.PENDING,
                PurchaseOrderStatus.APPROVED,
                PurchaseOrderStatus.PARTIALLY_RECEIVED
            ])
        ).count()
        total_value = db.query(func.sum(PurchaseOrder.total_amount)).filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.supplier_id == supplier.id,
            PurchaseOrder.status != PurchaseOrderStatus.CANCELLED
        ).scalar() or 0.0
        last_po = db.query(func.max(PurchaseOrder.created_at)).filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.supplier_id == supplier.id
        ).scalar()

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
            "total_orders_count": total_orders,
            "pending_orders_count": pending_orders,
            "total_purchased_value": float(total_value),
            "products_supplied_count": len(products_data),
            "last_purchase_date": last_po.date() if last_po else None,
            "created_at": supplier.created_at,
            "products": products_data,
            "recent_orders": orders_data
        }

    @staticmethod
    def update_supplier(db: Session, store: Store, supplier_id: int, sup_in: SupplierUpdate) -> Supplier:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        if sup_in.name and sup_in.name.strip().lower() != supplier.name.lower():
            dup = db.query(Supplier).filter(
                Supplier.store_id == store.id,
                Supplier.id != supplier.id,
                func.lower(Supplier.name) == func.lower(sup_in.name.strip())
            ).first()
            if dup:
                raise HTTPException(status_code=400, detail=f"A supplier with name '{sup_in.name}' already exists.")
            supplier.name = sup_in.name.strip()

        for field in [
            "contact_person", "phone", "email", "alternate_phone", "address",
            "city", "state", "postal_code", "tax_id", "website", "notes", "status"
        ]:
            val = getattr(sup_in, field, None)
            if val is not None:
                setattr(supplier, field, val)

        db.commit()
        backend_cache.delete(f"suppliers:{store.id}")
        return supplier

    @staticmethod
    def delete_supplier(db: Session, store: Store, supplier_id: int) -> dict:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        supplier.status = SupplierStatus.INACTIVE
        db.commit()
        db.refresh(supplier)
        backend_cache.delete(f"suppliers:{store.id}")
        return {"message": f"Supplier '{supplier.name}' deactivated (soft deleted).", "id": supplier.id, "status": "inactive"}

    @staticmethod
    def restore_supplier(db: Session, store: Store, supplier_id: int) -> dict:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        supplier.status = SupplierStatus.ACTIVE
        db.commit()
        db.refresh(supplier)
        backend_cache.delete(f"suppliers:{store.id}")
        return {"message": f"Supplier '{supplier.name}' reactivated.", "id": supplier.id, "status": "active"}

    @staticmethod
    def link_supplier_product(
        db: Session,
        store: Store,
        supplier_id: int,
        sp_in: SupplierProductCreate
    ) -> SupplierProduct:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        product_id = sp_in.product_id
        # Handle on-the-fly product creation if product_id is not provided but new_product_name is given
        if not product_id and sp_in.new_product_name:
            import re
            cat_id = sp_in.new_product_category_id
            if not cat_id:
                first_cat = db.query(Category).filter(Category.store_id == store.id).first()
                if not first_cat:
                    first_cat = Category(store_id=store.id, name="General Goods", slug="general-goods")
                    db.add(first_cat)
                    db.flush()
                cat_id = first_cat.id

            clean_name_prefix = re.sub(r'[^A-Za-z0-9]', '', sp_in.new_product_name).upper()[:6]
            sku = sp_in.new_product_sku or f"SKU-{clean_name_prefix}-{int(datetime.utcnow().timestamp()) % 10000}"
            p_price = float(sp_in.purchase_price) if sp_in.purchase_price > 0 else 0.0
            s_price = (
                float(sp_in.new_product_selling_price)
                if (sp_in.new_product_selling_price and sp_in.new_product_selling_price > 0)
                else round(p_price * 1.35, 2)
            )

            new_prod = Product(
                store_id=store.id,
                category_id=cat_id,
                name=sp_in.new_product_name.strip(),
                sku=sku,
                purchase_price=p_price,
                selling_price=s_price,
                unit="pcs",
                min_stock_level=10,
                reorder_quantity=50
            )
            db.add(new_prod)
            db.flush()

            # Create default inventory record
            inv = Inventory(
                store_id=store.id,
                product_id=new_prod.id,
                quantity_on_hand=0,
                quantity_reserved=0,
                quantity_damaged=0
            )
            db.add(inv)
            product_id = new_prod.id

        if not product_id:
            raise HTTPException(status_code=400, detail="Either product_id or new_product_name must be specified.")

        product = (
            db.query(Product)
            .options(joinedload(Product.category))
            .filter(Product.store_id == store.id, Product.id == product_id)
            .first()
        )
        if not product:
            raise HTTPException(status_code=404, detail="Product not found in current store.")

        # Check if already linked
        existing = db.query(SupplierProduct).filter(
            SupplierProduct.supplier_id == supplier.id,
            SupplierProduct.product_id == product.id
        ).first()

        code = sp_in.supplier_product_code or sp_in.supplier_sku or product.sku
        p_price = float(sp_in.purchase_price) if sp_in.purchase_price > 0 else (
            float(sp_in.last_purchase_price) if sp_in.last_purchase_price else float(product.purchase_price)
        )

        is_pref = sp_in.is_preferred
        if not is_pref:
            any_preferred = db.query(SupplierProduct.id).filter(
                SupplierProduct.store_id == store.id,
                SupplierProduct.product_id == product.id,
                SupplierProduct.is_preferred == True
            ).first()
            if not any_preferred:
                is_pref = True

        if is_pref:
            # Set other suppliers for this product to not preferred
            db.query(SupplierProduct).filter(
                SupplierProduct.store_id == store.id,
                SupplierProduct.product_id == product.id,
                SupplierProduct.supplier_id != supplier.id
            ).update({"is_preferred": False}, synchronize_session=False)

        if existing:
            existing.store_id = store.id
            existing.supplier_product_code = code
            existing.supplier_sku = code
            existing.purchase_price = p_price
            existing.last_purchase_price = p_price
            existing.lead_time_days = sp_in.lead_time_days
            existing.minimum_order_quantity = sp_in.minimum_order_quantity
            existing.is_preferred = is_pref
            if sp_in.notes is not None:
                existing.notes = sp_in.notes
            db.commit()
            backend_cache.delete(f"suppliers:{store.id}")
            existing.product = product
            existing.supplier = supplier
            return existing

        sp = SupplierProduct(
            store_id=store.id,
            supplier_id=supplier.id,
            product_id=product.id,
            supplier_product_code=code,
            supplier_sku=code,
            purchase_price=p_price,
            last_purchase_price=p_price,
            lead_time_days=sp_in.lead_time_days,
            minimum_order_quantity=sp_in.minimum_order_quantity,
            is_preferred=is_pref,
            notes=sp_in.notes
        )
        db.add(sp)
        db.commit()
        backend_cache.delete(f"suppliers:{store.id}")
        sp.product = product
        sp.supplier = supplier
        return sp

    @staticmethod
    def update_supplier_product(
        db: Session,
        store: Store,
        supplier_id: int,
        product_id: int,
        sp_in: SupplierProductUpdate
    ) -> SupplierProduct:
        sp = db.query(SupplierProduct).filter(
            SupplierProduct.store_id == store.id,
            SupplierProduct.supplier_id == supplier_id,
            SupplierProduct.product_id == product_id
        ).first()
        if not sp:
            raise HTTPException(status_code=404, detail="Product-supplier relationship not found.")

        if sp_in.supplier_product_code is not None:
            sp.supplier_product_code = sp_in.supplier_product_code
            sp.supplier_sku = sp_in.supplier_product_code
        if sp_in.supplier_sku is not None:
            sp.supplier_sku = sp_in.supplier_sku
            if not sp.supplier_product_code:
                sp.supplier_product_code = sp_in.supplier_sku
        if sp_in.purchase_price is not None:
            sp.purchase_price = float(sp_in.purchase_price)
            sp.last_purchase_price = float(sp_in.purchase_price)
        if sp_in.lead_time_days is not None:
            sp.lead_time_days = sp_in.lead_time_days
        if sp_in.minimum_order_quantity is not None:
            sp.minimum_order_quantity = sp_in.minimum_order_quantity
        if sp_in.notes is not None:
            sp.notes = sp_in.notes

        if sp_in.is_preferred is not None:
            if sp_in.is_preferred:
                db.query(SupplierProduct).filter(
                    SupplierProduct.store_id == store.id,
                    SupplierProduct.product_id == product_id,
                    SupplierProduct.supplier_id != supplier_id
                ).update({"is_preferred": False}, synchronize_session=False)
                sp.is_preferred = True
            else:
                sp.is_preferred = False

        db.commit()
        backend_cache.delete(f"suppliers:{store.id}")
        return sp

    @staticmethod
    def unlink_supplier_product(db: Session, store: Store, supplier_id: int, product_id: int) -> dict:
        sp = db.query(SupplierProduct).filter(
            SupplierProduct.store_id == store.id,
            SupplierProduct.supplier_id == supplier_id,
            SupplierProduct.product_id == product_id
        ).first()
        if not sp:
            raise HTTPException(status_code=404, detail="Product-supplier relationship not found.")

        was_preferred = sp.is_preferred
        db.delete(sp)
        db.flush()

        # If deleted relationship was preferred, promote another supplier to preferred if available
        if was_preferred:
            alt = db.query(SupplierProduct).filter(
                SupplierProduct.store_id == store.id,
                SupplierProduct.product_id == product_id
            ).first()
            if alt:
                alt.is_preferred = True

        db.commit()
        backend_cache.delete(f"suppliers:{store.id}")
        return {"message": "Product removed from supplier successfully."}

    @staticmethod
    def get_products_for_supplier(db: Session, store: Store, supplier_id: int) -> List[dict]:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        sp_rows = (
            db.query(SupplierProduct)
            .options(joinedload(SupplierProduct.product).joinedload(Product.category))
            .filter(SupplierProduct.supplier_id == supplier.id, SupplierProduct.store_id == store.id)
            .order_by(SupplierProduct.is_preferred.desc(), SupplierProduct.id.asc())
            .all()
        )
        results = []
        for sp in sp_rows:
            p = sp.product
            results.append({
                "id": sp.id,
                "store_id": sp.store_id,
                "supplier_id": sp.supplier_id,
                "product_id": sp.product_id,
                "supplier_name": supplier.name,
                "product_name": p.name if p else "Unknown",
                "product_sku": p.sku if p else "N/A",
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
                "created_at": sp.created_at,
            })
        return results

    @staticmethod
    def get_suppliers_for_product(db: Session, store: Store, product_id: int) -> List[dict]:
        product = db.query(Product).filter(Product.store_id == store.id, Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found.")

        sp_rows = (
            db.query(SupplierProduct)
            .options(joinedload(SupplierProduct.supplier))
            .filter(SupplierProduct.product_id == product.id, SupplierProduct.store_id == store.id)
            .order_by(SupplierProduct.is_preferred.desc(), SupplierProduct.id.asc())
            .all()
        )
        results = []
        for sp in sp_rows:
            s = sp.supplier
            results.append({
                "id": sp.id,
                "store_id": sp.store_id,
                "supplier_id": sp.supplier_id,
                "product_id": sp.product_id,
                "supplier_name": s.name if s else "Unknown",
                "product_name": product.name,
                "product_sku": product.sku,
                "category_name": product.category.name if product.category else "Uncategorized",
                "unit": product.unit,
                "supplier_product_code": sp.supplier_product_code or sp.supplier_sku,
                "supplier_sku": sp.supplier_sku or sp.supplier_product_code,
                "purchase_price": float(sp.purchase_price if sp.purchase_price > 0 else (sp.last_purchase_price or product.purchase_price)),
                "last_purchase_price": float(sp.last_purchase_price),
                "lead_time_days": sp.lead_time_days,
                "minimum_order_quantity": sp.minimum_order_quantity,
                "is_preferred": sp.is_preferred,
                "notes": sp.notes,
                "created_at": sp.created_at,
            })
        return results

    @staticmethod
    def create_purchase_order(db: Session, store: Store, po_in: PurchaseOrderCreate, user_id: Optional[int] = None) -> PurchaseOrder:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == po_in.supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        # Generate unique PO Number using timestamp without extra network round trip
        po_number = f"PO-{date.today().year}-{int(time.time() * 1000) % 1000000:06d}"

        # Batch-fetch all products in a single query
        prod_ids = [item_in.product_id for item_in in po_in.items]
        products = db.query(Product).filter(Product.store_id == store.id, Product.id.in_(prod_ids)).all()
        prod_map = {p.id: p for p in products}

        subtotal = 0.0
        tax_total = 0.0
        po_items = []

        for item_in in po_in.items:
            product = prod_map.get(item_in.product_id)
            if not product:
                raise HTTPException(status_code=404, detail=f"Product with id {item_in.product_id} not found.")

            line_cost = item_in.quantity_ordered * item_in.unit_cost
            line_tax = line_cost * (item_in.tax_rate / 100.0)
            subtotal += line_cost
            tax_total += line_tax

            po_item = PurchaseOrderItem(
                product_id=product.id,
                quantity_ordered=item_in.quantity_ordered,
                quantity_received=0,
                unit_cost=item_in.unit_cost,
                tax_rate=item_in.tax_rate,
                total_cost=line_cost + line_tax
            )
            po_item.product = product
            po_items.append(po_item)

        po = PurchaseOrder(
            store_id=store.id,
            po_number=po_number,
            supplier_id=supplier.id,
            status=PurchaseOrderStatus.PENDING,
            expected_delivery_date=po_in.expected_delivery_date,
            notes=po_in.notes,
            created_by_user_id=user_id,
            subtotal=subtotal,
            tax_amount=tax_total,
            total_amount=subtotal + tax_total,
            items=po_items
        )
        db.add(po)
        db.commit()
        po.supplier = supplier
        return po

    @staticmethod
    def receive_goods(db: Session, store: Store, gr_in: GoodsReceiptCreate, user_id: Optional[int] = None) -> GoodsReceipt:
        po = (
            db.query(PurchaseOrder)
            .options(joinedload(PurchaseOrder.items))
            .filter(
                PurchaseOrder.store_id == store.id,
                PurchaseOrder.id == gr_in.purchase_order_id
            )
            .first()
        )

        if not po:
            raise HTTPException(status_code=404, detail="Purchase order not found.")
        if po.status in [PurchaseOrderStatus.RECEIVED, PurchaseOrderStatus.CANCELLED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot receive goods for purchase order with status '{po.status.value}'."
            )

        # Generate Goods Receipt Number without extra network round-trip query
        receipt_num = f"GRN-{date.today().year}-{int(time.time() * 1000) % 1000000:06d}"

        # Batch-prefetch all related entities in single queries upfront (eliminates N+1 loop round-trips)
        prod_ids = list({item_in.product_id for item_in in gr_in.items})
        batch_numbers = list({item_in.batch_number for item_in in gr_in.items})

        products = db.query(Product).filter(Product.store_id == store.id, Product.id.in_(prod_ids)).all()
        prod_map = {p.id: p for p in products}

        po_items_map = {pi.id: pi for pi in po.items} if po.items else {}

        existing_batches = db.query(StockBatch).filter(
            StockBatch.store_id == store.id,
            StockBatch.product_id.in_(prod_ids),
            StockBatch.batch_number.in_(batch_numbers)
        ).all()
        batch_map = {(b.product_id, b.batch_number): b for b in existing_batches}

        inventories = db.query(Inventory).filter(
            Inventory.store_id == store.id,
            Inventory.product_id.in_(prod_ids)
        ).all()
        inv_map = {i.product_id: i for i in inventories}

        receipt = GoodsReceipt(
            store_id=store.id,
            purchase_order_id=po.id,
            receipt_number=receipt_num,
            received_date=date.today(),
            notes=gr_in.notes,
            received_by_user_id=user_id
        )
        db.add(receipt)

        gr_items = []
        for item_in in gr_in.items:
            product = prod_map.get(item_in.product_id)
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found.")

            # Record goods receipt item
            gr_item = GoodsReceiptItem(
                goods_receipt=receipt,
                purchase_order_item_id=item_in.purchase_order_item_id,
                product_id=product.id,
                quantity_received=item_in.quantity_received,
                batch_number=item_in.batch_number,
                manufacturing_date=item_in.manufacturing_date,
                expiry_date=item_in.expiry_date,
                unit_cost=item_in.unit_cost
            )
            db.add(gr_item)
            gr_items.append(gr_item)

            # Update purchase order item if linked
            if item_in.purchase_order_item_id and item_in.purchase_order_item_id in po_items_map:
                po_item = po_items_map[item_in.purchase_order_item_id]
                po_item.quantity_received += item_in.quantity_received

            # Update or create StockBatch in memory
            batch_key = (product.id, item_in.batch_number)
            batch = batch_map.get(batch_key)
            if batch:
                batch.received_quantity += item_in.quantity_received
                batch.current_quantity += item_in.quantity_received
                batch.status = BatchStatus.ACTIVE
            else:
                batch = StockBatch(
                    store_id=store.id,
                    product_id=product.id,
                    batch_number=item_in.batch_number,
                    manufacturing_date=item_in.manufacturing_date,
                    expiry_date=item_in.expiry_date,
                    received_quantity=item_in.quantity_received,
                    current_quantity=item_in.quantity_received,
                    purchase_cost=item_in.unit_cost,
                    status=BatchStatus.ACTIVE
                )
                db.add(batch)
                batch_map[batch_key] = batch

            # Update Inventory quantity_on_hand
            inv = inv_map.get(product.id)
            if not inv:
                inv = Inventory(
                    store_id=store.id,
                    product_id=product.id,
                    quantity_on_hand=0,
                    quantity_reserved=0,
                    quantity_damaged=0
                )
                db.add(inv)
                inv_map[product.id] = inv

            prev_qty = inv.quantity_on_hand
            inv.quantity_on_hand += item_in.quantity_received
            new_qty = inv.quantity_on_hand

            # Create immutable StockMovement
            movement = StockMovement(
                store_id=store.id,
                product_id=product.id,
                batch=batch,
                movement_type=MovementType.PURCHASE,
                quantity=item_in.quantity_received,
                previous_quantity=prev_qty,
                new_quantity=new_qty,
                unit_cost=item_in.unit_cost,
                reference_type="purchase_order",
                reference_id=po.po_number,
                notes=f"Received against {po.po_number} via {receipt_num}",
                performed_by_user_id=user_id
            )
            db.add(movement)

        # Check PO total received vs ordered to set status directly from in-memory PO items
        total_ordered = sum(i.quantity_ordered for i in po.items) if po.items else 0
        total_received = sum(i.quantity_received for i in po.items) if po.items else 0

        if total_received >= total_ordered:
            po.status = PurchaseOrderStatus.RECEIVED
        elif total_received > 0:
            po.status = PurchaseOrderStatus.PARTIALLY_RECEIVED

        db.commit()
        receipt.items = gr_items
        receipt.purchase_order = po
        return receipt

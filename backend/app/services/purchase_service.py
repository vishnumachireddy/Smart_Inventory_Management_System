from typing import List, Optional
from datetime import date, datetime
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.supplier import Supplier, SupplierProduct, SupplierStatus
from app.models.purchase import PurchaseOrder, PurchaseOrderItem, GoodsReceipt, GoodsReceiptItem, PurchaseOrderStatus
from app.models.inventory import Inventory, StockBatch, StockMovement, MovementType, BatchStatus
from app.models.catalog import Product
from app.models.auth import Store, User
from app.schemas.supplier import SupplierCreate, SupplierUpdate, SupplierProductCreate
from app.schemas.purchase import PurchaseOrderCreate, GoodsReceiptCreate


class PurchaseService:
    @staticmethod
    def create_supplier(db: Session, store: Store, sup_in: SupplierCreate) -> Supplier:
        supplier = Supplier(
            store_id=store.id,
            name=sup_in.name,
            contact_person=sup_in.contact_person,
            email=sup_in.email,
            phone=sup_in.phone,
            address=sup_in.address,
            tax_id=sup_in.tax_id,
            status=sup_in.status
        )
        db.add(supplier)
        db.commit()
        db.refresh(supplier)
        return supplier

    @staticmethod
    def get_suppliers(db: Session, store: Store) -> List[dict]:
        suppliers = db.query(Supplier).filter(Supplier.store_id == store.id).all()
        results = []
        for s in suppliers:
            po_count = db.query(PurchaseOrder).filter(PurchaseOrder.supplier_id == s.id).count()
            prods_count = db.query(SupplierProduct).filter(SupplierProduct.supplier_id == s.id).count()
            results.append({
                "id": s.id,
                "store_id": s.store_id,
                "name": s.name,
                "contact_person": s.contact_person,
                "email": s.email,
                "phone": s.phone,
                "address": s.address,
                "tax_id": s.tax_id,
                "status": s.status,
                "total_orders_count": po_count,
                "total_purchased_value": 0.0,
                "products_supplied_count": prods_count,
                "created_at": s.created_at
            })
        return results

    @staticmethod
    def link_supplier_product(db: Session, supplier_id: int, sp_in: SupplierProductCreate) -> SupplierProduct:
        existing = db.query(SupplierProduct).filter(
            SupplierProduct.supplier_id == supplier_id,
            SupplierProduct.product_id == sp_in.product_id
        ).first()
        if existing:
            existing.lead_time_days = sp_in.lead_time_days
            existing.last_purchase_price = sp_in.last_purchase_price
            if sp_in.supplier_sku:
                existing.supplier_sku = sp_in.supplier_sku
            db.commit()
            db.refresh(existing)
            return existing

        sp = SupplierProduct(
            supplier_id=supplier_id,
            product_id=sp_in.product_id,
            supplier_sku=sp_in.supplier_sku,
            lead_time_days=sp_in.lead_time_days,
            last_purchase_price=sp_in.last_purchase_price
        )
        db.add(sp)
        db.commit()
        db.refresh(sp)
        return sp

    @staticmethod
    def create_purchase_order(db: Session, store: Store, po_in: PurchaseOrderCreate, user_id: Optional[int] = None) -> PurchaseOrder:
        supplier = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.id == po_in.supplier_id).first()
        if not supplier:
            raise HTTPException(status_code=404, detail="Supplier not found.")

        # Generate unique PO Number
        po_count = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store.id).count()
        po_number = f"PO-{date.today().year}-{(po_count + 1):04d}"

        subtotal = 0.0
        tax_total = 0.0

        po = PurchaseOrder(
            store_id=store.id,
            po_number=po_number,
            supplier_id=supplier.id,
            status=PurchaseOrderStatus.PENDING,
            expected_delivery_date=po_in.expected_delivery_date,
            notes=po_in.notes,
            created_by_user_id=user_id,
            subtotal=0.0,
            tax_amount=0.0,
            total_amount=0.0
        )
        db.add(po)
        db.flush()

        for item_in in po_in.items:
            product = db.query(Product).filter(Product.store_id == store.id, Product.id == item_in.product_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product with id {item_in.product_id} not found.")

            line_cost = item_in.quantity_ordered * item_in.unit_cost
            line_tax = line_cost * (item_in.tax_rate / 100.0)
            subtotal += line_cost
            tax_total += line_tax

            po_item = PurchaseOrderItem(
                purchase_order_id=po.id,
                product_id=product.id,
                quantity_ordered=item_in.quantity_ordered,
                quantity_received=0,
                unit_cost=item_in.unit_cost,
                tax_rate=item_in.tax_rate,
                total_cost=line_cost + line_tax
            )
            db.add(po_item)

        po.subtotal = subtotal
        po.tax_amount = tax_total
        po.total_amount = subtotal + tax_total

        db.commit()
        db.refresh(po)
        return po

    @staticmethod
    def receive_goods(db: Session, store: Store, gr_in: GoodsReceiptCreate, user_id: Optional[int] = None) -> GoodsReceipt:
        po = db.query(PurchaseOrder).filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.id == gr_in.purchase_order_id
        ).with_for_update().first()

        if not po:
            raise HTTPException(status_code=404, detail="Purchase order not found.")
        if po.status in [PurchaseOrderStatus.RECEIVED, PurchaseOrderStatus.CANCELLED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot receive goods for purchase order with status '{po.status.value}'."
            )

        # Generate Goods Receipt Number
        receipt_count = db.query(GoodsReceipt).filter(GoodsReceipt.store_id == store.id).count()
        receipt_num = f"GRN-{date.today().year}-{(receipt_count + 1):04d}"

        receipt = GoodsReceipt(
            store_id=store.id,
            purchase_order_id=po.id,
            receipt_number=receipt_num,
            received_date=date.today(),
            notes=gr_in.notes,
            received_by_user_id=user_id
        )
        db.add(receipt)
        db.flush()

        for item_in in gr_in.items:
            product = db.query(Product).filter(Product.store_id == store.id, Product.id == item_in.product_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found.")

            # Record goods receipt item
            gr_item = GoodsReceiptItem(
                goods_receipt_id=receipt.id,
                purchase_order_item_id=item_in.purchase_order_item_id,
                product_id=product.id,
                quantity_received=item_in.quantity_received,
                batch_number=item_in.batch_number,
                manufacturing_date=item_in.manufacturing_date,
                expiry_date=item_in.expiry_date,
                unit_cost=item_in.unit_cost
            )
            db.add(gr_item)

            # Update purchase order item if linked
            if item_in.purchase_order_item_id:
                po_item = db.query(PurchaseOrderItem).filter(PurchaseOrderItem.id == item_in.purchase_order_item_id).first()
                if po_item:
                    po_item.quantity_received += item_in.quantity_received

            # Update or create StockBatch
            batch = db.query(StockBatch).filter(
                StockBatch.store_id == store.id,
                StockBatch.product_id == product.id,
                StockBatch.batch_number == item_in.batch_number
            ).first()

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
                db.flush()

            # Update Inventory quantity_on_hand
            inv = db.query(Inventory).filter(
                Inventory.store_id == store.id,
                Inventory.product_id == product.id
            ).with_for_update().first()

            if not inv:
                inv = Inventory(store_id=store.id, product_id=product.id, quantity_on_hand=0, quantity_reserved=0, quantity_damaged=0)
                db.add(inv)
                db.flush()

            prev_qty = inv.quantity_on_hand
            inv.quantity_on_hand += item_in.quantity_received
            new_qty = inv.quantity_on_hand

            # Create immutable StockMovement
            movement = StockMovement(
                store_id=store.id,
                product_id=product.id,
                batch_id=batch.id,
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

        # Check PO total received vs ordered to set status
        po_items = db.query(PurchaseOrderItem).filter(PurchaseOrderItem.purchase_order_id == po.id).all()
        total_ordered = sum(i.quantity_ordered for i in po_items)
        total_received = sum(i.quantity_received for i in po_items)

        if total_received >= total_ordered:
            po.status = PurchaseOrderStatus.RECEIVED
        elif total_received > 0:
            po.status = PurchaseOrderStatus.PARTIALLY_RECEIVED

        db.commit()
        db.refresh(receipt)
        return receipt

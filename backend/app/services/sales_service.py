from typing import List, Optional
from datetime import date, datetime
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.sales import Sale, SaleItem, SaleBatchAllocation, SaleReturn, PaymentMethod, PaymentStatus
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch, StockMovement, BatchStatus, MovementType
from app.models.auth import Store, User
from app.schemas.sales import CheckoutRequest, SaleReturnRequest


class SalesService:
    @staticmethod
    def process_checkout(db: Session, store: Store, checkout_in: CheckoutRequest, cashier_id: Optional[int] = None) -> Sale:
        """
        Executes complete POS checkout with strict FEFO batch allocation:
        1. Validates product availability
        2. Validates batch expiry (skips expired batches)
        3. Allocates stock using FEFO (First Expiry, First Out)
        4. Decrements batch and inventory quantities atomically
        5. Records sale items, allocations, and stock movements
        6. Rolls back on any failure to guarantee zero negative stock
        """
        if not checkout_in.items:
            raise HTTPException(status_code=400, detail="Cart is empty.")

        today = date.today()
        # Generate unique Invoice Number
        sales_count = db.query(Sale).filter(Sale.store_id == store.id).count()
        invoice_number = f"INV-{today.strftime('%Y%m%d')}-{(sales_count + 1):04d}"

        subtotal = 0.0
        tax_amount = 0.0
        discount_amount = 0.0
        total_cost_amount = 0.0

        sale = Sale(
            store_id=store.id,
            invoice_number=invoice_number,
            customer_name=checkout_in.customer_name or "Walk-in Customer",
            customer_phone=checkout_in.customer_phone,
            subtotal=0.0,
            discount_amount=0.0,
            tax_amount=0.0,
            total_amount=0.0,
            total_cost_amount=0.0,
            payment_method=checkout_in.payment_method,
            payment_status=PaymentStatus.PAID,
            cashier_user_id=cashier_id,
            notes=checkout_in.notes
        )
        db.add(sale)
        db.flush()

        for item in checkout_in.items:
            product = (
                db.query(Product)
                .filter(Product.store_id == store.id, Product.id == item.product_id)
                .first()
            )
            if not product:
                raise HTTPException(status_code=404, detail=f"Product ID {item.product_id} not found.")

            inv = (
                db.query(Inventory)
                .filter(Inventory.store_id == store.id, Inventory.product_id == product.id)
                .with_for_update()
                .first()
            )
            if not inv or inv.quantity_available < item.quantity:
                avail = inv.quantity_available if inv else 0
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient stock for '{product.name}'. Requested: {item.quantity}, Available: {avail}."
                )

            # Allocate using FEFO: active batches with non-expired dates sorted by earliest expiry date
            available_batches = (
                db.query(StockBatch)
                .filter(
                    StockBatch.store_id == store.id,
                    StockBatch.product_id == product.id,
                    StockBatch.current_quantity > 0,
                    StockBatch.expiry_date >= today,
                    StockBatch.status == BatchStatus.ACTIVE
                )
                .order_by(StockBatch.expiry_date.asc())
                .with_for_update()
                .all()
            )

            total_batch_stock = sum(b.current_quantity for b in available_batches)
            if total_batch_stock < item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Product '{product.name}' has unexpired valid batch stock of only {total_batch_stock}, which is less than requested quantity {item.quantity}."
                )

            # Unit prices & taxes
            unit_price = item.unit_price if item.unit_price is not None else float(product.selling_price)
            line_subtotal = item.quantity * unit_price
            line_tax = line_subtotal * (float(product.tax_percentage) / 100.0)
            line_discount = item.discount or 0.0
            line_total = line_subtotal + line_tax - line_discount

            sale_item = SaleItem(
                sale_id=sale.id,
                product_id=product.id,
                quantity=item.quantity,
                unit_price=unit_price,
                discount=line_discount,
                tax_amount=line_tax,
                total_price=line_total,
                cost_price=0.0
            )
            db.add(sale_item)
            db.flush()

            # Execute FEFO deduction
            remaining_to_allocate = item.quantity
            item_cost_sum = 0.0

            for batch in available_batches:
                if remaining_to_allocate <= 0:
                    break

                allocation_qty = min(batch.current_quantity, remaining_to_allocate)
                batch.current_quantity -= allocation_qty
                if batch.current_quantity == 0:
                    batch.status = BatchStatus.EXHAUSTED

                batch_cost = float(batch.purchase_cost)
                item_cost_sum += allocation_qty * batch_cost

                # Record allocation
                alloc = SaleBatchAllocation(
                    sale_item_id=sale_item.id,
                    batch_id=batch.id,
                    quantity=allocation_qty,
                    unit_cost=batch_cost
                )
                db.add(alloc)

                remaining_to_allocate -= allocation_qty

            sale_item.cost_price = item_cost_sum

            # Update inventory balance
            prev_inv_qty = inv.quantity_on_hand
            inv.quantity_on_hand -= item.quantity
            new_inv_qty = inv.quantity_on_hand

            # Create immutable StockMovement for sale
            movement = StockMovement(
                store_id=store.id,
                product_id=product.id,
                movement_type=MovementType.SALE,
                quantity=-item.quantity,
                previous_quantity=prev_inv_qty,
                new_quantity=new_inv_qty,
                unit_cost=float(item_cost_sum / item.quantity) if item.quantity > 0 else 0.0,
                reference_type="sale",
                reference_id=invoice_number,
                notes=f"Sold {item.quantity} units under invoice {invoice_number}",
                performed_by_user_id=cashier_id
            )
            db.add(movement)

            subtotal += line_subtotal
            tax_amount += line_tax
            discount_amount += line_discount
            total_cost_amount += item_cost_sum

        sale.subtotal = subtotal
        sale.tax_amount = tax_amount
        sale.discount_amount = discount_amount
        sale.total_amount = subtotal + tax_amount - discount_amount
        sale.total_cost_amount = total_cost_amount

        db.commit()
        db.refresh(sale)
        return sale

    @staticmethod
    def process_return(db: Session, store: Store, return_in: SaleReturnRequest, user_id: Optional[int] = None) -> SaleReturn:
        sale = db.query(Sale).filter(Sale.store_id == store.id, Sale.id == return_in.sale_id).first()
        if not sale:
            raise HTTPException(status_code=404, detail="Original sale transaction not found.")

        return_count = db.query(SaleReturn).filter(SaleReturn.store_id == store.id).count()
        return_number = f"RET-{date.today().strftime('%Y%m%d')}-{(return_count + 1):04d}"

        sale_return = SaleReturn(
            store_id=store.id,
            sale_id=sale.id,
            return_number=return_number,
            return_reason=return_in.return_reason,
            refund_amount=return_in.refund_amount,
            processed_by_user_id=user_id,
            notes=return_in.notes
        )
        db.add(sale_return)

        # Restock items if specified
        if return_in.items_to_restock:
            for item in return_in.items_to_restock:
                pid = item["product_id"]
                qty = item["quantity"]
                inv = db.query(Inventory).filter(Inventory.store_id == store.id, Inventory.product_id == pid).first()
                if inv:
                    prev_q = inv.quantity_on_hand
                    inv.quantity_on_hand += qty
                    movement = StockMovement(
                        store_id=store.id,
                        product_id=pid,
                        movement_type=MovementType.RETURN,
                        quantity=qty,
                        previous_quantity=prev_q,
                        new_quantity=inv.quantity_on_hand,
                        reference_type="sale_return",
                        reference_id=return_number,
                        notes=f"Returned from invoice {sale.invoice_number}",
                        performed_by_user_id=user_id
                    )
                    db.add(movement)

        sale.payment_status = PaymentStatus.REFUNDED
        db.commit()
        db.refresh(sale_return)
        return sale_return

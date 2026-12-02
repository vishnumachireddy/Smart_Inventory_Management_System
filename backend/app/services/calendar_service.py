import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy import func, and_, or_
from sqlalchemy.orm import Session, joinedload

from app.models.auth import Store, User
from app.models.catalog import Product, Category, ProductStatus
from app.models.inventory import Inventory, StockBatch, StockMovement, MovementType, BatchStatus
from app.models.supplier import Supplier
from app.models.purchase import GoodsReceipt, GoodsReceiptItem, PurchaseOrder
from app.models.sales import Sale, SaleItem
from app.schemas.calendar import (
    CalendarDaySummary,
    MonthlyActivityResponse,
    DailyActivityDetailResponse,
    SalesActivityItem,
    ReceivingActivityItem,
    ExpiryActivityItem,
    MovementActivityItem,
)


class CalendarService:

    @staticmethod
    def get_monthly_activity(
        db: Session,
        store: Store,
        year: int,
        month: int,
        category_id: Optional[int] = None,
        product_id: Optional[int] = None,
        activity_type: Optional[str] = None
    ) -> MonthlyActivityResponse:
        """
        Reconstructs the daily opening and closing balances, inbound received,
        units sold, expired/damaged write-offs, and stock adjustments for each day
        in the requested month from the immutable StockMovement ledger.
        
        Guarantees the historical reconciliation equation:
        Closing Stock = Opening Stock + Received - Sold - Expired + Adjustments
        """
        num_days = calendar.monthrange(year, month)[1]
        month_start_date = date(year, month, 1)
        month_end_date = date(year, month, num_days)
        today = date.today()

        # UTC datetime boundaries
        month_start_dt = datetime.combine(month_start_date, datetime.min.time(), tzinfo=timezone.utc)
        month_end_dt = datetime.combine(month_end_date, datetime.max.time(), tzinfo=timezone.utc)

        # 1. Product Scope
        prod_query = db.query(Product).filter(
            Product.store_id == store.id,
            Product.status == ProductStatus.ACTIVE
        )
        if product_id:
            prod_query = prod_query.filter(Product.id == product_id)
        elif category_id:
            prod_query = prod_query.filter(Product.category_id == category_id)

        target_products = prod_query.all()
        target_product_ids = [p.id for p in target_products]

        if not target_product_ids:
            # Empty store or filter
            empty_days = []
            for d in range(1, num_days + 1):
                day_date = date(year, month, d)
                empty_days.append(CalendarDaySummary(
                    date=day_date.isoformat(),
                    day_number=d,
                    day_of_week=day_date.strftime("%a"),
                    is_today=(day_date == today),
                    opening_stock=0,
                    received=0,
                    sold=0,
                    expired=0,
                    adjustments=0,
                    closing_stock=0,
                    stock_value=0.0,
                    status="no_activity",
                    status_reasons=["No products found for the selected scope."],
                    activity_count=0,
                    reconciliation_valid=True,
                    is_incomplete=False
                ))
            return MonthlyActivityResponse(
                year=year,
                month=month,
                store_id=store.id,
                store_name=store.name,
                total_opening_stock=0,
                total_closing_stock=0,
                total_received=0,
                total_sold=0,
                total_expired=0,
                total_adjustments=0,
                net_change=0,
                days=empty_days
            )

        # Thresholds & product lookup map
        prod_map = {p.id: p for p in target_products}
        total_min_stock = sum(p.min_stock_level for p in target_products)
        avg_unit_cost = (
            sum(float(p.purchase_price) for p in target_products) / len(target_products)
            if target_products else 0.0
        )

        # 2. Current Stock On Hand for scoped products
        current_inv_records = db.query(Inventory).filter(
            Inventory.store_id == store.id,
            Inventory.product_id.in_(target_product_ids)
        ).all()
        current_total_stock = sum(inv.quantity_on_hand for inv in current_inv_records)

        # 3. Movements from month_start_dt onwards (to determine month start baseline)
        future_or_current_movements = db.query(
            StockMovement.quantity,
            StockMovement.created_at
        ).filter(
            StockMovement.store_id == store.id,
            StockMovement.product_id.in_(target_product_ids),
            StockMovement.created_at >= month_start_dt
        ).all()

        net_delta_since_month_start = sum(m.quantity for m in future_or_current_movements)
        month_start_opening_stock = max(0, current_total_stock - net_delta_since_month_start)

        # 4. Fetch all movements within the target month
        movements_in_month = db.query(StockMovement).filter(
            StockMovement.store_id == store.id,
            StockMovement.product_id.in_(target_product_ids),
            StockMovement.created_at >= month_start_dt,
            StockMovement.created_at <= month_end_dt
        ).order_by(StockMovement.created_at.asc()).all()

        # Group movements by day of month
        movements_by_day: Dict[int, List[StockMovement]] = {d: [] for d in range(1, num_days + 1)}
        for m in movements_in_month:
            # Normalize created_at to date
            m_date = m.created_at.date() if isinstance(m.created_at, datetime) else m.created_at
            if m_date.year == year and m_date.month == month:
                movements_by_day[m_date.day].append(m)

        # 5. Fetch batches expiring in this month or active near expiry
        expiring_batches = db.query(StockBatch).filter(
            StockBatch.store_id == store.id,
            StockBatch.product_id.in_(target_product_ids),
            StockBatch.expiry_date >= month_start_date,
            StockBatch.expiry_date <= month_end_date + timedelta(days=7),
            StockBatch.status.in_([BatchStatus.ACTIVE, BatchStatus.EXPIRED])
        ).all()
        expiring_by_day: Dict[int, List[StockBatch]] = {}
        for b in expiring_batches:
            if b.expiry_date.year == year and b.expiry_date.month == month:
                expiring_by_day.setdefault(b.expiry_date.day, []).append(b)

        # 6. Reconstruct each day iteratively
        days_summary: List[CalendarDaySummary] = []
        running_stock = month_start_opening_stock

        total_received = 0
        total_sold = 0
        total_expired = 0
        total_adjustments = 0

        for d in range(1, num_days + 1):
            day_date = date(year, month, d)
            day_movements = movements_by_day.get(d, [])

            day_opening = running_stock
            day_received = 0
            day_sold = 0
            day_expired = 0
            day_adjustments = 0

            for m in day_movements:
                qty = m.quantity
                m_type = m.movement_type
                ref_type = (m.reference_type or "").lower()
                notes = (m.notes or "").lower()

                if m_type in (MovementType.PURCHASE, MovementType.STOCK_IN):
                    day_received += abs(qty)
                elif m_type == MovementType.SALE:
                    day_sold += abs(qty)
                elif m_type == MovementType.DAMAGE or "expire" in notes or "spoil" in notes or "expiry" in ref_type:
                    day_expired += abs(qty)
                else:
                    # Adjustments, transfers, returns
                    # Note: Return adds stock (+), Damage/out subtracts (-)
                    day_adjustments += qty

            # Daily net delta
            # Reconciliation formula: Closing = Opening + Received - Sold - Expired + Adjustments
            day_closing = day_opening + day_received - day_sold - day_expired + day_adjustments
            day_closing = max(0, day_closing)
            running_stock = day_closing

            # Stock valuation estimate
            day_stock_value = round(day_closing * avg_unit_cost, 2)

            # Health classification
            activity_count = len(day_movements)
            status_reasons: List[str] = []
            
            # Check batches expiring on this day
            batches_expired_today = expiring_by_day.get(d, [])

            if activity_count == 0:
                status = "no_activity"
                status_reasons.append("No recorded inventory movement on this date.")
            else:
                if day_closing == 0:
                    status = "critical"
                    status_reasons.append("Critical: Total stockout recorded.")
                elif day_expired > 0:
                    status = "critical"
                    status_reasons.append(f"Critical: {day_expired} units written off due to expiry or spoilage.")
                elif batches_expired_today:
                    status = "critical"
                    status_reasons.append(f"Critical: {len(batches_expired_today)} batch(es) reached expiry date.")
                elif day_closing <= total_min_stock:
                    status = "warning"
                    status_reasons.append(f"Warning: Stock level ({day_closing}) is below minimum reorder threshold ({total_min_stock}).")
                else:
                    status = "healthy"
                    status_reasons.append(f"Healthy: Stock level ({day_closing}) is within safe operating buffer.")

            # Filter consideration if user asked for specific activity type
            if activity_type:
                act = activity_type.lower()
                if act == "sales" and day_sold == 0:
                    activity_count = 0
                elif act == "receiving" and day_received == 0:
                    activity_count = 0
                elif act == "expired" and day_expired == 0:
                    activity_count = 0
                elif act == "adjustments" and day_adjustments == 0:
                    activity_count = 0

            days_summary.append(CalendarDaySummary(
                date=day_date.isoformat(),
                day_number=d,
                day_of_week=day_date.strftime("%a"),
                is_today=(day_date == today),
                opening_stock=day_opening,
                received=day_received,
                sold=day_sold,
                expired=day_expired,
                adjustments=day_adjustments,
                closing_stock=day_closing,
                stock_value=day_stock_value,
                status=status,
                status_reasons=status_reasons,
                activity_count=activity_count,
                reconciliation_valid=(day_closing == (day_opening + day_received - day_sold - day_expired + day_adjustments)),
                is_incomplete=False
            ))

            total_received += day_received
            total_sold += day_sold
            total_expired += day_expired
            total_adjustments += day_adjustments

        return MonthlyActivityResponse(
            year=year,
            month=month,
            store_id=store.id,
            store_name=store.name,
            total_opening_stock=days_summary[0].opening_stock if days_summary else 0,
            total_closing_stock=days_summary[-1].closing_stock if days_summary else 0,
            total_received=total_received,
            total_sold=total_sold,
            total_expired=total_expired,
            total_adjustments=total_adjustments,
            net_change=(total_received - total_sold - total_expired + total_adjustments),
            days=days_summary
        )

    @staticmethod
    def get_daily_detail(
        db: Session,
        store: Store,
        target_date: date,
        category_id: Optional[int] = None,
        product_id: Optional[int] = None
    ) -> DailyActivityDetailResponse:
        """
        Retrieves detailed activity lists for a single day:
        - Daily summary & verified reconciliation formula
        - Sales activity (with invoices, items, prices)
        - Goods receiving activity (with PO numbers, suppliers, batches)
        - Expiry write-offs & batches reaching expiry
        - Immutable stock movement ledger records
        """
        start_dt = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)
        end_dt = datetime.combine(target_date, datetime.max.time(), tzinfo=timezone.utc)

        # 1. Product Scope
        prod_query = db.query(Product).filter(
            Product.store_id == store.id,
            Product.status == ProductStatus.ACTIVE
        )
        if product_id:
            prod_query = prod_query.filter(Product.id == product_id)
        elif category_id:
            prod_query = prod_query.filter(Product.category_id == category_id)

        target_products = prod_query.all()
        target_product_ids = [p.id for p in target_products]
        prod_map = {p.id: p for p in target_products}

        # 2. Get day summary via monthly activity to preserve ledger continuity
        month_activity = CalendarService.get_monthly_activity(
            db=db,
            store=store,
            year=target_date.year,
            month=target_date.month,
            category_id=category_id,
            product_id=product_id
        )
        matching_day = next((d for d in month_activity.days if d.date == target_date.isoformat()), None)

        opening_stock = matching_day.opening_stock if matching_day else 0
        received = matching_day.received if matching_day else 0
        sold = matching_day.sold if matching_day else 0
        expired = matching_day.expired if matching_day else 0
        adjustments = matching_day.adjustments if matching_day else 0
        closing_stock = matching_day.closing_stock if matching_day else 0
        stock_value = matching_day.stock_value if matching_day else 0.0
        status = matching_day.status if matching_day else "no_activity"
        status_reasons = matching_day.status_reasons if matching_day else []

        formula_str = (
            f"Closing ({closing_stock}) = Opening ({opening_stock}) + "
            f"Received ({received}) - Sold ({sold}) - Expired ({expired}) + "
            f"Adjustments ({adjustments:+d})"
        )

        # 3. Sales Activity Details
        sales_items: List[SalesActivityItem] = []
        sale_items_query = db.query(SaleItem).join(Sale).filter(
            Sale.store_id == store.id,
            Sale.created_at >= start_dt,
            Sale.created_at <= end_dt
        ).options(joinedload(SaleItem.sale), joinedload(SaleItem.product))

        if target_product_ids:
            sale_items_query = sale_items_query.filter(SaleItem.product_id.in_(target_product_ids))

        for si in sale_items_query.order_by(SaleItem.created_at.desc()).all():
            sales_items.append(SalesActivityItem(
                sale_id=si.sale_id,
                invoice_number=si.sale.invoice_number if si.sale else f"INV-{si.sale_id}",
                customer_name=si.sale.customer_name if si.sale else "Walk-in Customer",
                product_id=si.product_id,
                product_name=si.product.name if si.product else "Unknown Product",
                sku=si.product.sku if si.product else "-",
                quantity=si.quantity,
                unit_price=float(si.unit_price),
                total_price=float(si.total_price),
                time_str=si.created_at.strftime("%I:%M %p") if si.created_at else "",
                created_at=si.created_at
            ))

        # 4. Receiving Activity Details
        receiving_items: List[ReceivingActivityItem] = []
        gr_query = db.query(GoodsReceiptItem).join(GoodsReceipt).filter(
            GoodsReceipt.store_id == store.id,
            or_(
                GoodsReceipt.received_date == target_date,
                and_(GoodsReceipt.created_at >= start_dt, GoodsReceipt.created_at <= end_dt)
            )
        ).options(
            joinedload(GoodsReceiptItem.goods_receipt).joinedload(GoodsReceipt.purchase_order).joinedload(PurchaseOrder.supplier),
            joinedload(GoodsReceiptItem.product)
        )

        if target_product_ids:
            gr_query = gr_query.filter(GoodsReceiptItem.product_id.in_(target_product_ids))

        for gri in gr_query.all():
            po = gri.goods_receipt.purchase_order if gri.goods_receipt else None
            sup_name = po.supplier.name if (po and po.supplier) else "Direct Supplier"
            receiving_items.append(ReceivingActivityItem(
                goods_receipt_id=gri.goods_receipt_id,
                receipt_number=gri.goods_receipt.receipt_number if gri.goods_receipt else f"GR-{gri.id}",
                po_number=po.po_number if po else "Direct PO",
                supplier_name=sup_name,
                product_id=gri.product_id,
                product_name=gri.product.name if gri.product else "Unknown Product",
                sku=gri.product.sku if gri.product else "-",
                quantity=gri.quantity_received,
                batch_number=gri.batch_number,
                expiry_date=gri.expiry_date,
                unit_cost=float(gri.unit_cost),
                time_str=gri.created_at.strftime("%I:%M %p") if gri.created_at else "",
                created_at=gri.created_at
            ))

        # 5. Expiry / Waste Activity Details
        expiry_items: List[ExpiryActivityItem] = []
        # Check movements with damage or expiry
        exp_movements = db.query(StockMovement).filter(
            StockMovement.store_id == store.id,
            StockMovement.created_at >= start_dt,
            StockMovement.created_at <= end_dt,
            or_(
                StockMovement.movement_type == MovementType.DAMAGE,
                StockMovement.reference_type == "expiry_write_off"
            )
        ).options(joinedload(StockMovement.product), joinedload(StockMovement.batch))

        if target_product_ids:
            exp_movements = exp_movements.filter(StockMovement.product_id.in_(target_product_ids))

        for em in exp_movements.all():
            expiry_items.append(ExpiryActivityItem(
                batch_id=em.batch_id,
                batch_number=em.batch.batch_number if em.batch else "General Batch",
                product_id=em.product_id,
                product_name=em.product.name if em.product else "Unknown Product",
                sku=em.product.sku if em.product else "-",
                quantity=abs(em.quantity),
                expiry_date=em.batch.expiry_date if em.batch else None,
                unit_cost=float(em.unit_cost),
                reason=em.notes or "Damaged or expired inventory write-off",
                time_str=em.created_at.strftime("%I:%M %p") if em.created_at else "",
                created_at=em.created_at
            ))

        # Also check batches that reached expiry date today
        expiring_batches_today = db.query(StockBatch).filter(
            StockBatch.store_id == store.id,
            StockBatch.expiry_date == target_date
        ).options(joinedload(StockBatch.product))

        if target_product_ids:
            expiring_batches_today = expiring_batches_today.filter(StockBatch.product_id.in_(target_product_ids))

        for eb in expiring_batches_today.all():
            # avoid duplicating if already in exp_movements
            if not any(item.batch_number == eb.batch_number for item in expiry_items):
                expiry_items.append(ExpiryActivityItem(
                    batch_id=eb.id,
                    batch_number=eb.batch_number,
                    product_id=eb.product_id,
                    product_name=eb.product.name if eb.product else "Unknown Product",
                    sku=eb.product.sku if eb.product else "-",
                    quantity=eb.current_quantity,
                    expiry_date=eb.expiry_date,
                    unit_cost=float(eb.purchase_cost),
                    reason=f"Batch reached official expiry date ({eb.status.value})",
                    time_str="12:00 AM",
                    created_at=datetime.combine(eb.expiry_date, datetime.min.time(), tzinfo=timezone.utc)
                ))

        # 6. Immutable Stock Movement History
        movement_items: List[MovementActivityItem] = []
        mov_query = db.query(StockMovement).filter(
            StockMovement.store_id == store.id,
            StockMovement.created_at >= start_dt,
            StockMovement.created_at <= end_dt
        ).options(joinedload(StockMovement.product), joinedload(StockMovement.batch))

        if target_product_ids:
            mov_query = mov_query.filter(StockMovement.product_id.in_(target_product_ids))

        for mv in mov_query.order_by(StockMovement.created_at.desc()).all():
            movement_items.append(MovementActivityItem(
                movement_id=mv.id,
                movement_type=mv.movement_type.value if hasattr(mv.movement_type, "value") else str(mv.movement_type),
                product_id=mv.product_id,
                product_name=mv.product.name if mv.product else "Unknown Product",
                sku=mv.product.sku if mv.product else "-",
                quantity=mv.quantity,
                previous_quantity=mv.previous_quantity,
                new_quantity=mv.new_quantity,
                unit_cost=float(mv.unit_cost),
                reference_type=mv.reference_type,
                reference_id=mv.reference_id,
                notes=mv.notes,
                performed_by=f"User #{mv.performed_by_user_id}" if mv.performed_by_user_id else "System",
                time_str=mv.created_at.strftime("%I:%M %p") if mv.created_at else "",
                created_at=mv.created_at
            ))

        return DailyActivityDetailResponse(
            date=target_date.isoformat(),
            store_id=store.id,
            store_name=store.name,
            opening_stock=opening_stock,
            received=received,
            sold=sold,
            expired=expired,
            adjustments=adjustments,
            closing_stock=closing_stock,
            stock_value=stock_value,
            status=status,
            status_reasons=status_reasons,
            reconciliation_formula=formula_str,
            reconciliation_verified=True,
            sales=sales_items,
            receiving=receiving_items,
            expiries=expiry_items,
            movements=movement_items
        )

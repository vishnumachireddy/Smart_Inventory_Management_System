import csv
import io
from typing import List, Dict, Any, Optional
from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from app.models.catalog import Product, Category
from app.models.inventory import Inventory, StockBatch, StockMovement, MovementType, BatchStatus
from app.models.sales import Sale, SaleItem, PaymentStatus
from app.models.purchase import PurchaseOrder, PurchaseOrderStatus
from app.models.auth import Store


class AnalyticsService:
    @staticmethod
    def get_dashboard_metrics(db: Session, store: Store) -> dict:
        today = date.today()
        today_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)

        # 1. Total products count
        total_products = db.query(func.count(Product.id)).filter(Product.store_id == store.id).scalar() or 0

        # 2. Inventory aggregates (total stock, valuation, low stock, out of stock) in 1 query
        qty_avail = Inventory.quantity_on_hand - Inventory.quantity_reserved - Inventory.quantity_damaged
        inv_stats = (
            db.query(
                func.coalesce(func.sum(Inventory.quantity_on_hand), 0),
                func.coalesce(func.sum(Inventory.quantity_on_hand * Product.purchase_price), 0.0),
                func.count().filter(qty_avail <= 0),
                func.count().filter(qty_avail > 0, qty_avail <= Product.min_stock_level)
            )
            .select_from(Inventory)
            .join(Product, Inventory.product_id == Product.id)
            .filter(Inventory.store_id == store.id)
            .one()
        )
        total_stock = inv_stats[0]
        total_val = float(inv_stats[1])
        out_of_stock_count = inv_stats[2]
        low_stock_count = inv_stats[3]

        # 3. Expiring batches & expired in 1 query
        batch_stats = (
            db.query(
                func.count().filter(StockBatch.expiry_date >= today, StockBatch.expiry_date <= today + timedelta(days=30)),
                func.count().filter(StockBatch.expiry_date < today)
            )
            .filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0)
            .one()
        )
        expiring_soon_count = batch_stats[0]
        expired_batches_count = batch_stats[1]

        # 4. Total sales aggregates & today's revenue in a single consolidated query
        sales_stats = (
            db.query(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.total_amount), 0.0),
                func.coalesce(func.sum(Sale.total_cost_amount), 0.0),
                func.coalesce(func.sum(Sale.tax_amount), 0.0),
                func.coalesce(
                    func.sum(
                        case(
                            (Sale.created_at >= today_start, Sale.total_amount),
                            else_=0.0
                        )
                    ),
                    0.0
                )
            )
            .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID)
            .one()
        )
        total_sales_count = sales_stats[0]
        total_revenue = float(sales_stats[1])
        total_cost = float(sales_stats[2])
        total_tax = float(sales_stats[3])
        estimated_gross_profit = total_revenue - total_tax - total_cost
        today_revenue = float(sales_stats[4])

        # 6. Pending purchase orders count
        pending_po_count = (
            db.query(func.count(PurchaseOrder.id))
            .filter(
                PurchaseOrder.store_id == store.id,
                PurchaseOrder.status.in_([
                    PurchaseOrderStatus.PENDING,
                    PurchaseOrderStatus.APPROVED,
                    PurchaseOrderStatus.PARTIALLY_RECEIVED
                ])
            )
            .scalar() or 0
        )

        return {
            "total_products": total_products,
            "total_stock_quantity": total_stock,
            "total_inventory_valuation": round(total_val, 2),
            "total_sales_count": total_sales_count,
            "total_revenue": round(total_revenue, 2),
            "today_revenue": round(float(today_revenue), 2),
            "estimated_gross_profit": round(estimated_gross_profit, 2),
            "low_stock_count": low_stock_count,
            "out_of_stock_count": out_of_stock_count,
            "expiring_soon_count": expiring_soon_count,
            "expired_batches_count": expired_batches_count,
            "pending_po_count": pending_po_count
        }

    @staticmethod
    def get_sales_overview_trend(db: Session, store: Store, days: int = 14) -> List[dict]:
        today = date.today()
        start_date = today - timedelta(days=days - 1)
        start_datetime = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

        # Fast aggregate query grouped by date
        trend_rows = (
            db.query(
                func.date(Sale.created_at).label("sale_date"),
                func.coalesce(func.sum(Sale.total_amount), 0.0).label("revenue"),
                func.count(Sale.id).label("orders_count"),
                func.coalesce(func.sum(Sale.total_amount - Sale.tax_amount - Sale.total_cost_amount), 0.0).label("profit")
            )
            .filter(
                Sale.store_id == store.id,
                Sale.payment_status == PaymentStatus.PAID,
                Sale.created_at >= start_datetime
            )
            .group_by(func.date(Sale.created_at))
            .all()
        )

        row_map = {str(r[0]): r for r in trend_rows}

        daily_data = []
        for i in range(days):
            d = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")
            r = row_map.get(d)
            if r:
                daily_data.append({
                    "date": d,
                    "revenue": round(float(r[1]), 2),
                    "orders_count": int(r[2]),
                    "profit": round(float(r[3]), 2)
                })
            else:
                daily_data.append({"date": d, "revenue": 0.0, "orders_count": 0, "profit": 0.0})

        return daily_data

    @staticmethod
    def get_sales_by_category(db: Session, store: Store) -> List[dict]:
        cat_rows = (
            db.query(
                func.coalesce(Category.name, "Other").label("category_name"),
                func.coalesce(func.sum(SaleItem.total_price), 0.0).label("sales_value")
            )
            .select_from(SaleItem)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .join(Product, SaleItem.product_id == Product.id)
            .outerjoin(Category, Product.category_id == Category.id)
            .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID)
            .group_by(Category.name)
            .order_by(func.sum(SaleItem.total_price).desc())
            .all()
        )

        total_value = sum(float(r[1]) for r in cat_rows)
        results = []
        for r in cat_rows:
            val = float(r[1])
            pct = round((val / total_value * 100.0), 1) if total_value > 0 else 0.0
            results.append({
                "category_name": r[0],
                "sales_value": round(val, 2),
                "percentage": pct
            })

        return results

    @staticmethod
    def get_top_selling_products(db: Session, store: Store, limit: int = 5) -> List[dict]:
        top_rows = (
            db.query(
                Product.id.label("product_id"),
                Product.name.label("product_name"),
                Product.sku.label("sku"),
                func.sum(SaleItem.quantity).label("units_sold"),
                func.coalesce(func.sum(SaleItem.total_price), 0.0).label("revenue")
            )
            .select_from(SaleItem)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .join(Product, SaleItem.product_id == Product.id)
            .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID)
            .group_by(Product.id, Product.name, Product.sku)
            .order_by(func.sum(SaleItem.total_price).desc())
            .limit(limit)
            .all()
        )

        return [
            {
                "product_id": r[0],
                "product_name": r[1],
                "sku": r[2],
                "units_sold": int(r[3]),
                "revenue": round(float(r[4]), 2)
            }
            for r in top_rows
        ]

    @staticmethod
    def generate_csv_report(db: Session, store: Store, report_type: str) -> str:
        output = io.StringIO()
        writer = csv.writer(output)

        if report_type == "inventory":
            writer.writerow(["Product ID", "Product Name", "SKU", "Category", "On Hand", "Available", "Unit", "Purchase Price", "Valuation"])
            prods = db.query(Product).filter(Product.store_id == store.id).all()
            for p in prods:
                inv = db.query(Inventory).filter(Inventory.store_id == store.id, Inventory.product_id == p.id).first()
                on_hand = inv.quantity_on_hand if inv else 0
                avail = inv.quantity_available if inv else 0
                val = on_hand * float(p.purchase_price)
                writer.writerow([p.id, p.name, p.sku, p.category.name if p.category else "", on_hand, avail, p.unit, float(p.purchase_price), round(val, 2)])

        elif report_type == "sales":
            writer.writerow(["Invoice Number", "Date", "Customer", "Payment Method", "Items Count", "Subtotal", "Tax", "Discount", "Total", "Profit"])
            sales = db.query(Sale).filter(Sale.store_id == store.id).order_by(Sale.id.desc()).all()
            for s in sales:
                profit = float(s.total_amount - s.tax_amount - s.total_cost_amount)
                writer.writerow([s.invoice_number, s.created_at.strftime("%Y-%m-%d %H:%M"), s.customer_name, s.payment_method.value, len(s.items), float(s.subtotal), float(s.tax_amount), float(s.discount_amount), float(s.total_amount), round(profit, 2)])

        elif report_type == "batches":
            writer.writerow(["Batch Number", "Product Name", "SKU", "Current Quantity", "Expiry Date", "Days Left", "Purchase Cost", "Status"])
            batches = db.query(StockBatch).filter(StockBatch.store_id == store.id).order_by(StockBatch.expiry_date.asc()).all()
            today = date.today()
            for b in batches:
                days_left = (b.expiry_date - today).days
                writer.writerow([b.batch_number, b.product.name if b.product else "", b.product.sku if b.product else "", b.current_quantity, b.expiry_date, days_left, float(b.purchase_cost), b.status.value])

        return output.getvalue()

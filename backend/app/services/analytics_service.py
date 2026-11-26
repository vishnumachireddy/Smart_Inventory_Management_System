import csv
import io
from typing import List, Dict, Any, Optional
from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func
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

        # Products count
        total_products = db.query(Product).filter(Product.store_id == store.id).count()

        # Inventory aggregates
        inventories = db.query(Inventory).filter(Inventory.store_id == store.id).all()
        total_stock = sum(i.quantity_on_hand for i in inventories)
        
        # Total inventory valuation
        products = db.query(Product).filter(Product.store_id == store.id).all()
        prod_map = {p.id: p for p in products}
        total_val = sum(i.quantity_on_hand * float(prod_map[i.product_id].purchase_price) for i in inventories if i.product_id in prod_map)

        # Low stock & out of stock
        low_stock_count = 0
        out_of_stock_count = 0
        for i in inventories:
            p = prod_map.get(i.product_id)
            if not p:
                continue
            avail = i.quantity_available
            if avail <= 0:
                out_of_stock_count += 1
            elif avail <= p.min_stock_level:
                low_stock_count += 1

        # Expiring batches & expired
        batches = db.query(StockBatch).filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0).all()
        expiring_soon_count = sum(1 for b in batches if 0 <= (b.expiry_date - today).days <= 30)
        expired_batches_count = sum(1 for b in batches if (b.expiry_date - today).days < 0)

        # Sales metrics
        sales = db.query(Sale).filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID).all()
        total_sales_count = len(sales)
        total_revenue = sum(float(s.total_amount) for s in sales)
        total_cost = sum(float(s.total_cost_amount) for s in sales)
        total_tax = sum(float(s.tax_amount) for s in sales)
        estimated_gross_profit = total_revenue - total_tax - total_cost

        # Today's revenue
        today_sales = [s for s in sales if s.created_at.date() == today]
        today_revenue = sum(float(s.total_amount) for s in today_sales)

        # Pending purchase orders
        pending_po_count = db.query(PurchaseOrder).filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.status.in_([PurchaseOrderStatus.PENDING, PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED])
        ).count()

        return {
            "total_products": total_products,
            "total_stock_quantity": total_stock,
            "total_inventory_valuation": round(total_val, 2),
            "total_sales_count": total_sales_count,
            "total_revenue": round(total_revenue, 2),
            "today_revenue": round(today_revenue, 2),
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

        sales = db.query(Sale).filter(
            Sale.store_id == store.id,
            Sale.payment_status == PaymentStatus.PAID,
            func.date(Sale.created_at) >= start_date
        ).all()

        daily_data = {}
        for i in range(days):
            d = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")
            daily_data[d] = {"date": d, "revenue": 0.0, "orders_count": 0, "profit": 0.0}

        for s in sales:
            d_str = s.created_at.strftime("%Y-%m-%d")
            if d_str in daily_data:
                rev = float(s.total_amount)
                cost = float(s.total_cost_amount)
                tax = float(s.tax_amount)
                daily_data[d_str]["revenue"] += rev
                daily_data[d_str]["orders_count"] += 1
                daily_data[d_str]["profit"] += (rev - tax - cost)

        return list(daily_data.values())

    @staticmethod
    def get_sales_by_category(db: Session, store: Store) -> List[dict]:
        categories = db.query(Category).filter(Category.store_id == store.id).all()
        cat_map = {c.id: c.name for c in categories}
        cat_sales = {c.name: 0.0 for c in categories}
        cat_sales["Other"] = 0.0

        sale_items = (
            db.query(SaleItem, Product)
            .join(Product, SaleItem.product_id == Product.id)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID)
            .all()
        )

        total_value = 0.0
        for item, prod in sale_items:
            cat_name = cat_map.get(prod.category_id, "Other")
            val = float(item.total_price)
            cat_sales[cat_name] = cat_sales.get(cat_name, 0.0) + val
            total_value += val

        results = []
        for name, val in cat_sales.items():
            if val > 0 or len(cat_sales) <= 5:
                pct = round((val / total_value * 100.0), 1) if total_value > 0 else 0.0
                results.append({
                    "category_name": name,
                    "sales_value": round(val, 2),
                    "percentage": pct
                })

        return sorted(results, key=lambda x: x["sales_value"], reverse=True)

    @staticmethod
    def get_top_selling_products(db: Session, store: Store, limit: int = 5) -> List[dict]:
        sale_items = (
            db.query(SaleItem, Product)
            .join(Product, SaleItem.product_id == Product.id)
            .join(Sale, SaleItem.sale_id == Sale.id)
            .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID)
            .all()
        )

        agg = {}
        for item, prod in sale_items:
            if prod.id not in agg:
                agg[prod.id] = {
                    "product_id": prod.id,
                    "product_name": prod.name,
                    "sku": prod.sku,
                    "units_sold": 0,
                    "revenue": 0.0
                }
            agg[prod.id]["units_sold"] += item.quantity
            agg[prod.id]["revenue"] += float(item.total_price)

        top_list = sorted(agg.values(), key=lambda x: x["revenue"], reverse=True)[:limit]
        return top_list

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

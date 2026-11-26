import re
from datetime import date, datetime, timedelta
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.catalog import Product, Category
from app.models.inventory import Inventory, StockBatch
from app.models.sales import Sale, SaleItem, PaymentStatus
from app.models.purchase import PurchaseOrder, PurchaseOrderStatus
from app.models.auth import Store
from app.ml.recommendations import InventoryOptimizationEngine


class AIAssistantEngine:
    @staticmethod
    def answer_query(db: Session, store: Store, question: str) -> Dict[str, Any]:
        """
        Natural language inventory assistant grounded strictly in verified database records.
        Handles questions regarding:
        - Low stock & out-of-stock items
        - Reorder recommendations
        - Fast-selling & top revenue items
        - Expiring products & batches
        - Inventory valuation & stock levels
        - Declining / dead stock
        """
        q = question.lower().strip()
        today = date.today()

        # Intent 1: Low stock / Out of stock
        if (
            any(w in q for w in ["low stock", "low in stock", "out of stock", "shortage", "running low", "empty"])
            or ("low" in q and "stock" in q)
        ):
            inventories = db.query(Inventory).filter(Inventory.store_id == store.id).all()
            prods = {p.id: p for p in db.query(Product).filter(Product.store_id == store.id).all()}

            low_items = []
            out_items = []
            for inv in inventories:
                p = prods.get(inv.product_id)
                if not p:
                    continue
                avail = inv.quantity_available
                if avail == 0:
                    out_items.append(f"• **{p.name}** (SKU: `{p.sku}`): 0 available (Min threshold: {p.min_stock_level})")
                elif avail <= p.min_stock_level:
                    low_items.append(f"• **{p.name}** (SKU: `{p.sku}`): {avail} {p.unit} remaining (Min threshold: {p.min_stock_level})")

            answer_parts = []
            if out_items:
                answer_parts.append(f"⚠️ **Out of Stock ({len(out_items)} items):**\n" + "\n".join(out_items[:8]))
            if low_items:
                answer_parts.append(f"📉 **Low Stock ({len(low_items)} items):**\n" + "\n".join(low_items[:8]))

            if not answer_parts:
                answer = "All inventory stock levels are currently healthy and above their minimum safety thresholds."
            else:
                answer = "\n\n".join(answer_parts)

            return {
                "question": question,
                "answer": answer,
                "intent": "stock_status",
                "data_summary": {"out_of_stock_count": len(out_items), "low_stock_count": len(low_items)},
                "suggested_actions": [
                    {"label": "View Reorder Recommendations", "path": "/ai-insights"},
                    {"label": "Open Inventory Ledger", "path": "/inventory"}
                ]
            }

        # Intent 2: Reorders & What to buy
        if any(w in q for w in ["reorder", "purchase", "what should i buy", "what to order", "restock"]):
            recs = InventoryOptimizationEngine.get_reorder_recommendations(db, store)
            urgent = [r for r in recs if r["urgency"] in ["Critical", "High"]]

            if not urgent:
                answer = "Based on current daily demand and safety buffer calculations, there are no urgent reorders required today."
                actions = [{"label": "View All Products", "path": "/products"}]
            else:
                items_str = []
                for r in urgent[:6]:
                    items_str.append(f"• **{r['product_name']}**: Recommend ordering **{r['recommended_quantity']} units** from {r['supplier_name']} (Est. cost: ${r['estimated_cost']:,.2f}) — *{r['urgency']} priority*")
                answer = f"Found **{len(urgent)} items** that need reordering based on current lead times and lead-time demand:\n\n" + "\n".join(items_str)
                actions = [
                    {"label": "Generate Purchase Orders", "path": "/purchases"},
                    {"label": "Review Full Optimization Plan", "path": "/ai-insights"}
                ]

            return {
                "question": question,
                "answer": answer,
                "intent": "reorder_recommendation",
                "data_summary": {"items_requiring_reorder": len(urgent)},
                "suggested_actions": actions
            }

        # Intent 3: Expiry & Batches
        if any(w in q for w in ["expire", "expiry", "batch", "spoiled", "near expiry", "this month"]):
            batches = (
                db.query(StockBatch)
                .filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0)
                .order_by(StockBatch.expiry_date.asc())
                .all()
            )

            expired = []
            expiring_soon = []
            for b in batches:
                days_left = (b.expiry_date - today).days
                p_name = b.product.name if b.product else "Unknown"
                if days_left < 0:
                    expired.append(f"• **{p_name}** (Batch `{b.batch_number}`): Expired on {b.expiry_date} ({b.current_quantity} units)")
                elif days_left <= 30:
                    expiring_soon.append(f"• **{p_name}** (Batch `{b.batch_number}`): Expires in **{days_left} days** on {b.expiry_date} ({b.current_quantity} units remaining)")

            resp = []
            if expired:
                resp.append(f"🛑 **Expired Batches ({len(expired)}):**\n" + "\n".join(expired[:6]))
            if expiring_soon:
                resp.append(f"⏳ **Expiring Within 30 Days ({len(expiring_soon)}):**\n" + "\n".join(expiring_soon[:6]))

            if not resp:
                answer = "Great news! There are no batches expiring in the next 30 days, and no expired stock on hand."
            else:
                answer = "\n\n".join(resp)

            return {
                "question": question,
                "answer": answer,
                "intent": "expiry_status",
                "data_summary": {"expired_count": len(expired), "near_expiry_count": len(expiring_soon)},
                "suggested_actions": [
                    {"label": "Manage Batches", "path": "/batches"},
                    {"label": "Record Stock Adjustment", "path": "/inventory"}
                ]
            }

        # Intent 4: Top selling / Fast moving / Highest revenue
        if any(w in q for w in ["fastest", "top selling", "best seller", "highest revenue", "popular"]):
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
                    agg[prod.id] = {"name": prod.name, "units": 0, "rev": 0.0}
                agg[prod.id]["units"] += item.quantity
                agg[prod.id]["rev"] += float(item.total_price)

            top = sorted(agg.values(), key=lambda x: x["rev"], reverse=True)[:5]
            if not top:
                answer = "No recorded sales transactions yet in this store."
            else:
                lines = [f"{i+1}. **{t['name']}**: {t['units']} units sold (${t['rev']:,.2f} revenue)" for i, t in enumerate(top)]
                answer = "Here are your top performing products by total sales revenue:\n\n" + "\n".join(lines)

            return {
                "question": question,
                "answer": answer,
                "intent": "top_products",
                "data_summary": {"top_products": top},
                "suggested_actions": [{"label": "View Sales Analytics", "path": "/reports"}]
            }

        # Intent 5: Total inventory valuation / metrics
        if any(w in q for w in ["valuation", "total inventory value", "total stock", "worth", "how much stock"]):
            prods = db.query(Product).filter(Product.store_id == store.id).all()
            inventories = db.query(Inventory).filter(Inventory.store_id == store.id).all()
            total_qty = sum(i.quantity_on_hand for i in inventories)
            prod_map = {p.id: p for p in prods}
            total_val = sum(i.quantity_on_hand * float(prod_map[i.product_id].purchase_price) for i in inventories if i.product_id in prod_map)

            answer = (
                f"Your total inventory valuation is **${total_val:,.2f}** across **{len(prods)} active products** "
                f"with a cumulative quantity of **{total_qty:,} units** in store `{store.name}`."
            )
            return {
                "question": question,
                "answer": answer,
                "intent": "valuation_query",
                "data_summary": {"total_valuation": total_val, "total_units": total_qty, "total_products": len(prods)},
                "suggested_actions": [{"label": "Download Inventory Valuation CSV", "path": "/reports"}]
            }

        # Default fallback: Comprehensive Store Status Summary
        prods_count = db.query(Product).filter(Product.store_id == store.id).count()
        sales_count = db.query(Sale).filter(Sale.store_id == store.id).count()
        pending_po = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store.id, PurchaseOrder.status == PurchaseOrderStatus.PENDING).count()

        answer = (
            f"Here is a quick snapshot of **{store.name}**:\n"
            f"• **Catalog Size:** {prods_count} registered products\n"
            f"• **Total Sales Transactions:** {sales_count} recorded sales\n"
            f"• **Pending Purchase Orders:** {pending_po} awaiting delivery\n\n"
            f"You can ask me questions like:\n"
            f"- *Which products are low in stock?*\n"
            f"- *What should I reorder today?*\n"
            f"- *Which products are selling fastest?*\n"
            f"- *Which items expire this month?*\n"
            f"- *What is my total inventory valuation?*"
        )
        return {
            "question": question,
            "answer": answer,
            "intent": "general_overview",
            "suggested_actions": [
                {"label": "Open Main Dashboard", "path": "/"},
                {"label": "Check AI Forecasting", "path": "/ai-insights"}
            ]
        }

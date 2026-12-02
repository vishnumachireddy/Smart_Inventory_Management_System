import math
import numpy as np
from datetime import date, timedelta, datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, case
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch
from app.models.supplier import SupplierProduct, Supplier
from app.models.purchase import PurchaseOrder, PurchaseOrderItem, PurchaseOrderStatus
from app.models.sales import Sale, SaleItem, PaymentStatus
from app.models.auth import Store


class InventoryOptimizationEngine:
    @staticmethod
    def get_reorder_recommendations(db: Session, store: Store) -> List[Dict[str, Any]]:
        """
        Calculates mathematically grounded reorder recommendations using batch queries:
        - Lead-time demand = Daily Average Demand * Lead Time (days)
        - Safety stock = Z * sqrt(Lead Time) * StdDev(Demand) (Z=1.65 for 95% service level)
        - Reorder Point (ROP) = Lead-Time Demand + Safety Stock
        - Recommended Order Quantity considering available stock, incoming purchase orders, and supplier minimums.
        """
        products = (
            db.query(Product)
            .options(joinedload(Product.category))
            .filter(Product.store_id == store.id, Product.status == "active")
            .all()
        )
        if not products:
            return []

        prod_ids = [p.id for p in products]

        # Batch 1: Inventories
        inv_records = db.query(Inventory).filter(
            Inventory.store_id == store.id,
            Inventory.product_id.in_(prod_ids)
        ).all()
        inv_map = {i.product_id: i for i in inv_records}

        # Batch 2: Supplier Products
        all_sps_records = (
            db.query(SupplierProduct)
            .options(joinedload(SupplierProduct.supplier))
            .filter(
                SupplierProduct.store_id == store.id,
                SupplierProduct.product_id.in_(prod_ids)
            )
            .all()
        )
        sps_by_product = {}
        for sp in all_sps_records:
            sps_by_product.setdefault(sp.product_id, []).append(sp)

        # Batch 3: Incoming POs
        incoming_rows = (
            db.query(
                PurchaseOrderItem.product_id,
                func.sum(PurchaseOrderItem.quantity_ordered - PurchaseOrderItem.quantity_received).label("incoming_qty")
            )
            .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
            .filter(
                PurchaseOrder.store_id == store.id,
                PurchaseOrderItem.product_id.in_(prod_ids),
                PurchaseOrder.status.in_([
                    PurchaseOrderStatus.PENDING,
                    PurchaseOrderStatus.APPROVED,
                    PurchaseOrderStatus.PARTIALLY_RECEIVED
                ])
            )
            .group_by(PurchaseOrderItem.product_id)
            .all()
        )
        incoming_map = {row[0]: max(0, int(row[1] or 0)) for row in incoming_rows}

        # Batch 4: Past 30 days daily sales for all products
        today = date.today()
        start_date = today - timedelta(days=30)
        start_dt = datetime.combine(start_date, datetime.min.time())

        sales_records = (
            db.query(
                SaleItem.product_id,
                func.date(Sale.created_at).label("sale_date"),
                func.sum(SaleItem.quantity).label("total_qty")
            )
            .join(Sale, Sale.id == SaleItem.sale_id)
            .filter(
                Sale.store_id == store.id,
                SaleItem.product_id.in_(prod_ids),
                Sale.payment_status == PaymentStatus.PAID,
                Sale.created_at >= start_dt
            )
            .group_by(SaleItem.product_id, func.date(Sale.created_at))
            .all()
        )
        sales_by_prod_date = {}
        for pid, sdate, total_qty in sales_records:
            sales_by_prod_date.setdefault(pid, {})[str(sdate)] = float(total_qty or 0.0)

        results = []

        for p in products:
            inv = inv_map.get(p.id)
            q_on_hand = inv.quantity_on_hand if inv else 0
            q_reserved = inv.quantity_reserved if inv else 0
            q_damaged = inv.quantity_damaged if inv else 0
            q_available = max(0, q_on_hand - q_reserved - q_damaged)

            all_sps = sps_by_product.get(p.id, [])
            preferred_sp = next((sp for sp in all_sps if sp.is_preferred), None)
            selected_sp = preferred_sp or (all_sps[0] if all_sps else None)

            lead_time = selected_sp.lead_time_days if selected_sp else 7
            supplier_id = selected_sp.supplier_id if selected_sp else None
            supplier_name = selected_sp.supplier.name if (selected_sp and selected_sp.supplier) else "No Linked Supplier"
            min_order_qty = selected_sp.minimum_order_quantity if selected_sp else 1
            unit_cost = (
                float(selected_sp.purchase_price)
                if (selected_sp and selected_sp.purchase_price > 0)
                else (float(selected_sp.last_purchase_price) if (selected_sp and selected_sp.last_purchase_price > 0) else float(p.purchase_price))
            )

            alternative_suppliers = []
            for alt in all_sps:
                if alt.supplier_id != (selected_sp.supplier_id if selected_sp else None):
                    alt_price = float(alt.purchase_price if alt.purchase_price > 0 else (alt.last_purchase_price or p.purchase_price))
                    alternative_suppliers.append({
                        "supplier_id": alt.supplier_id,
                        "supplier_name": alt.supplier.name if alt.supplier else "Unknown",
                        "purchase_price": alt_price,
                        "lead_time_days": alt.lead_time_days,
                        "minimum_order_quantity": alt.minimum_order_quantity,
                        "is_preferred": alt.is_preferred
                    })

            incoming_qty = incoming_map.get(p.id, 0)

            # In-memory 30-day time series calculation
            p_sales = sales_by_prod_date.get(p.id, {})
            quantities = [p_sales.get((start_date + timedelta(days=d)).strftime("%Y-%m-%d"), 0.0) for d in range(31)]
            avg_daily_demand = float(np.mean(quantities))
            std_daily_demand = float(np.std(quantities)) if len(quantities) > 1 else 0.5

            if avg_daily_demand <= 0:
                avg_daily_demand = max(0.2, p.min_stock_level / 30.0)
                std_daily_demand = 0.3

            z_factor = 1.65
            safety_stock = round(z_factor * math.sqrt(lead_time) * std_daily_demand, 1)
            lead_time_demand = round(avg_daily_demand * lead_time, 1)
            reorder_point = round(lead_time_demand + safety_stock, 1)

            expected_stockout_days = int(q_available / avg_daily_demand) if avg_daily_demand > 0 else 999

            cycle_stock = avg_daily_demand * 14
            target_stock = lead_time_demand + safety_stock + cycle_stock
            net_inventory_position = q_available + incoming_qty

            raw_rec_qty = target_stock - net_inventory_position
            rec_qty = max(0, int(math.ceil(raw_rec_qty)))
            if rec_qty > 0 and rec_qty < p.reorder_quantity:
                rec_qty = p.reorder_quantity
            if rec_qty > 0 and rec_qty < min_order_qty:
                rec_qty = min_order_qty

            if q_available <= 0:
                urgency = "Critical"
            elif net_inventory_position <= reorder_point:
                urgency = "High" if q_available <= safety_stock else "Normal"
            elif expected_stockout_days > 60:
                urgency = "Overstocked"
                rec_qty = 0
            else:
                urgency = "Normal"

            explanation = (
                f"Daily demand is {avg_daily_demand:.1f} {p.unit}/day. "
                f"With {lead_time} days supplier lead time, Lead-Time Demand is {lead_time_demand:.1f} and "
                f"Safety Stock is {safety_stock:.1f} (ROP = {reorder_point:.1f}). "
                f"Current available ({q_available}) + incoming POs ({incoming_qty}) = {net_inventory_position}. "
            )
            if rec_qty > 0:
                explanation += f"Reordering {rec_qty} {p.unit} will secure 21 days of buffer stock."
            else:
                explanation += "Stock level is adequate; no immediate reorder needed."

            results.append({
                "product_id": p.id,
                "product_name": p.name,
                "sku": p.sku,
                "category_name": p.category.name if p.category else "General",
                "current_stock": q_on_hand,
                "reserved_stock": q_reserved,
                "available_stock": q_available,
                "incoming_po_stock": incoming_qty,
                "lead_time_days": lead_time,
                "average_daily_demand": round(avg_daily_demand, 2),
                "lead_time_demand": lead_time_demand,
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "recommended_quantity": rec_qty,
                "urgency": urgency,
                "expected_stockout_days": expected_stockout_days if expected_stockout_days < 999 else None,
                "supplier_id": supplier_id,
                "supplier_name": supplier_name,
                "is_preferred_supplier": selected_sp.is_preferred if selected_sp else False,
                "supplier_purchase_price": unit_cost,
                "supplier_moq": min_order_qty,
                "supplier_lead_time": lead_time,
                "alternative_suppliers": alternative_suppliers,
                "estimated_cost": round(rec_qty * unit_cost, 2),
                "explanation": explanation
            })

        urgency_order = {"Critical": 0, "High": 1, "Normal": 2, "Overstocked": 3}
        return sorted(results, key=lambda x: (urgency_order.get(x["urgency"], 4), -x["recommended_quantity"]))

    @staticmethod
    def get_inventory_intelligence(db: Session, store: Store) -> Dict[str, List[Dict[str, Any]]]:
        """
        Classifies all products using batch queries into:
        - Fast-Moving
        - Slow-Moving
        - Non-Moving
        - Dead Stock
        - Overstocked
        """
        products = (
            db.query(Product)
            .options(joinedload(Product.category))
            .filter(Product.store_id == store.id, Product.status == "active")
            .all()
        )
        if not products:
            return {"fast_moving": [], "slow_moving": [], "non_moving": [], "dead_stock": [], "overstocked": []}

        prod_ids = [p.id for p in products]

        # Batch 1: Inventory levels
        inv_records = db.query(Inventory).filter(
            Inventory.store_id == store.id,
            Inventory.product_id.in_(prod_ids)
        ).all()
        inv_map = {i.product_id: i for i in inv_records}

        # Batch 2: 30-day and 60-day sales in single aggregated query
        today = date.today()
        thirty_days_ago_dt = datetime.combine(today - timedelta(days=30), datetime.min.time())
        sixty_days_ago_dt = datetime.combine(today - timedelta(days=60), datetime.min.time())

        sales_counts = (
            db.query(
                SaleItem.product_id,
                func.sum(
                    case((Sale.created_at >= thirty_days_ago_dt, SaleItem.quantity), else_=0)
                ).label("sales_30d"),
                func.sum(SaleItem.quantity).label("sales_60d")
            )
            .join(Sale, SaleItem.sale_id == Sale.id)
            .filter(
                Sale.store_id == store.id,
                SaleItem.product_id.in_(prod_ids),
                Sale.payment_status == PaymentStatus.PAID,
                Sale.created_at >= sixty_days_ago_dt
            )
            .group_by(SaleItem.product_id)
            .all()
        )
        sales_30d_map = {row[0]: float(row[1] or 0.0) for row in sales_counts}
        sales_60d_map = {row[0]: float(row[2] or 0.0) for row in sales_counts}

        fast_moving = []
        slow_moving = []
        non_moving = []
        dead_stock = []
        overstocked = []

        for p in products:
            inv = inv_map.get(p.id)
            q_hand = inv.quantity_on_hand if inv else 0

            sales_30d = sales_30d_map.get(p.id, 0.0)
            sales_60d = sales_60d_map.get(p.id, 0.0)

            velocity_daily = round(sales_30d / 30.0, 2)
            days_of_supply = round(q_hand / velocity_daily, 1) if velocity_daily > 0 else 999.0
            turnover_ratio = round((sales_30d * 12) / max(1, q_hand), 2)

            item_data = {
                "product_id": p.id,
                "product_name": p.name,
                "category_name": p.category.name if p.category else "General",
                "sku": p.sku,
                "velocity_classification": "",
                "stock_turnover_ratio": turnover_ratio,
                "days_of_supply": days_of_supply if days_of_supply < 999 else 0.0,
                "sales_velocity_daily": velocity_daily,
                "total_quantity_sold_30d": int(sales_30d),
                "current_stock": q_hand,
                "status_recommendation": ""
            }

            if sales_30d >= 30 or velocity_daily >= 1.5:
                item_data["velocity_classification"] = "Fast-Moving"
                item_data["status_recommendation"] = "High sales velocity. Ensure safety stock buffers to prevent stockouts."
                fast_moving.append(item_data)
            elif sales_30d > 0:
                item_data["velocity_classification"] = "Slow-Moving"
                item_data["status_recommendation"] = "Moderate turnover. Maintain standard reorder point."
                slow_moving.append(item_data)
            elif sales_60d == 0 and q_hand > 0:
                item_data["velocity_classification"] = "Dead Stock"
                item_data["status_recommendation"] = "Zero sales in 60+ days with tied capital. Consider promotional discount or supplier return."
                dead_stock.append(item_data)
            else:
                item_data["velocity_classification"] = "Non-Moving"
                item_data["status_recommendation"] = "No recent sales. Monitor customer demand closely."
                non_moving.append(item_data)

            if days_of_supply > 60 and q_hand > p.min_stock_level * 3:
                overstock_item = dict(item_data)
                overstock_item["velocity_classification"] = "Overstocked"
                overstock_item["status_recommendation"] = f"Excess inventory detected ({days_of_supply:.0f} days supply). Halt pending purchases."
                overstocked.append(overstock_item)

        return {
            "fast_moving": sorted(fast_moving, key=lambda x: x["sales_velocity_daily"], reverse=True),
            "slow_moving": slow_moving,
            "non_moving": non_moving,
            "dead_stock": sorted(dead_stock, key=lambda x: x["current_stock"], reverse=True),
            "overstocked": sorted(overstocked, key=lambda x: x["days_of_supply"], reverse=True)
        }

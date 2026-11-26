import math
import numpy as np
from datetime import date, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch
from app.models.supplier import SupplierProduct, Supplier
from app.models.purchase import PurchaseOrder, PurchaseOrderItem, PurchaseOrderStatus
from app.models.sales import Sale, SaleItem, PaymentStatus
from app.models.auth import Store
from app.ml.forecasting import DemandForecastingEngine


class InventoryOptimizationEngine:
    @staticmethod
    def get_reorder_recommendations(db: Session, store: Store) -> List[Dict[str, Any]]:
        """
        Calculates mathematically grounded reorder recommendations using:
        - Lead-time demand = Daily Average Demand * Lead Time (days)
        - Safety stock = Z * sqrt(Lead Time) * StdDev(Demand) (Z=1.65 for 95% service level)
        - Reorder Point (ROP) = Lead-Time Demand + Safety Stock
        - Recommended Order Quantity considering available stock, incoming purchase orders, and supplier minimums.
        """
        products = db.query(Product).filter(Product.store_id == store.id, Product.status == "active").all()
        results = []
        today = date.today()

        for p in products:
            inv = db.query(Inventory).filter(Inventory.store_id == store.id, Inventory.product_id == p.id).first()
            q_on_hand = inv.quantity_on_hand if inv else 0
            q_reserved = inv.quantity_reserved if inv else 0
            q_damaged = inv.quantity_damaged if inv else 0
            q_available = max(0, q_on_hand - q_reserved - q_damaged)

            # Get supplier lead time and supplier details
            sp = db.query(SupplierProduct).filter(SupplierProduct.product_id == p.id).first()
            lead_time = sp.lead_time_days if sp else 7
            supplier_id = sp.supplier_id if sp else None
            supplier_name = sp.supplier.name if sp and sp.supplier else "Preferred Supplier"
            unit_cost = float(sp.last_purchase_price) if sp and sp.last_purchase_price > 0 else float(p.purchase_price)

            # Get incoming purchase orders for this product
            incoming_po_items = (
                db.query(PurchaseOrderItem)
                .join(PurchaseOrder, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
                .filter(
                    PurchaseOrder.store_id == store.id,
                    PurchaseOrderItem.product_id == p.id,
                    PurchaseOrder.status.in_([PurchaseOrderStatus.PENDING, PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED])
                )
                .all()
            )
            incoming_qty = sum(max(0, i.quantity_ordered - i.quantity_received) for i in incoming_po_items)

            # Historical sales standard deviation & average daily demand (past 30 days)
            daily_sales_df = DemandForecastingEngine.get_historical_daily_sales(db, store.id, p.id, lookback_days=30)
            quantities = daily_sales_df["quantity"].values
            avg_daily_demand = float(np.mean(quantities))
            std_daily_demand = float(np.std(quantities)) if len(quantities) > 1 else 0.5

            if avg_daily_demand <= 0:
                avg_daily_demand = max(0.2, p.min_stock_level / 30.0)
                std_daily_demand = 0.3

            # Safety Stock: Z * sqrt(LeadTime) * StdDev(Demand) with Z=1.65 (95% service level)
            z_factor = 1.65
            safety_stock = round(z_factor * math.sqrt(lead_time) * std_daily_demand, 1)
            lead_time_demand = round(avg_daily_demand * lead_time, 1)
            reorder_point = round(lead_time_demand + safety_stock, 1)

            # Expected stockout days
            expected_stockout_days = int(q_available / avg_daily_demand) if avg_daily_demand > 0 else 999

            # Recommended purchase quantity
            # Target stock covers lead time + safety stock + 14 days cycle stock
            cycle_stock = avg_daily_demand * 14
            target_stock = lead_time_demand + safety_stock + cycle_stock
            net_inventory_position = q_available + incoming_qty
            
            raw_rec_qty = target_stock - net_inventory_position
            rec_qty = max(0, int(math.ceil(raw_rec_qty)))
            # Align with product's defined reorder quantity minimum
            if rec_qty > 0 and rec_qty < p.reorder_quantity:
                rec_qty = p.reorder_quantity

            # Urgency categorization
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
                "estimated_cost": round(rec_qty * unit_cost, 2),
                "explanation": explanation
            })

        # Sort priority: Critical first, then High, then Normal
        urgency_order = {"Critical": 0, "High": 1, "Normal": 2, "Overstocked": 3}
        return sorted(results, key=lambda x: (urgency_order.get(x["urgency"], 4), -x["recommended_quantity"]))

    @staticmethod
    def get_inventory_intelligence(db: Session, store: Store) -> Dict[str, List[Dict[str, Any]]]:
        """
        Classifies all products into:
        - Fast-Moving
        - Slow-Moving
        - Non-Moving
        - Dead Stock
        - Overstocked
        """
        products = db.query(Product).filter(Product.store_id == store.id, Product.status == "active").all()
        fast_moving = []
        slow_moving = []
        non_moving = []
        dead_stock = []
        overstocked = []

        today = date.today()
        thirty_days_ago = today - timedelta(days=30)
        sixty_days_ago = today - timedelta(days=60)

        for p in products:
            inv = db.query(Inventory).filter(Inventory.store_id == store.id, Inventory.product_id == p.id).first()
            q_hand = inv.quantity_on_hand if inv else 0

            # 30-day sales volume
            sales_30d = (
                db.query(func.coalesce(func.sum(SaleItem.quantity), 0))
                .join(Sale, SaleItem.sale_id == Sale.id)
                .filter(
                    Sale.store_id == store.id,
                    SaleItem.product_id == p.id,
                    Sale.payment_status == PaymentStatus.PAID,
                    func.date(Sale.created_at) >= thirty_days_ago
                )
                .scalar()
            ) or 0

            # 60-day sales volume
            sales_60d = (
                db.query(func.coalesce(func.sum(SaleItem.quantity), 0))
                .join(Sale, SaleItem.sale_id == Sale.id)
                .filter(
                    Sale.store_id == store.id,
                    SaleItem.product_id == p.id,
                    Sale.payment_status == PaymentStatus.PAID,
                    func.date(Sale.created_at) >= sixty_days_ago
                )
                .scalar()
            ) or 0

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

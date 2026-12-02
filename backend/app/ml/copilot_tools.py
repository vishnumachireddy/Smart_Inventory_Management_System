import re
import math
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from app.models.auth import User, Store, StoreMembership, UserRole, StoreApplication, OnboardingStatus
from app.models.catalog import Product
from app.models.inventory import Inventory, StockBatch, StockMovement, BatchStatus, MovementType
from app.models.supplier import Supplier, SupplierProduct
from app.models.purchase import PurchaseOrder, PurchaseOrderItem, GoodsReceipt, GoodsReceiptItem, PurchaseOrderStatus
from app.models.sales import Sale, SaleItem, SaleReturn, PaymentStatus
from app.ml.forecasting import DemandForecastingEngine
from app.ml.recommendations import InventoryOptimizationEngine
from app.core.cache import backend_cache


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# =============================================================================
# PROMPT INJECTION & RBAC TOPIC GUARDRAILS
# =============================================================================

_SQL_INJECTION_PATTERNS = [
    r"\b(drop|truncate|alter)\s+table\b",
    r"\bdelete\s+from\b",
    r"\binsert\s+into\b",
    r"\bupdate\s+\w+\s+set\b",
    r"\bunion\s+(all\s+)?select\b",
    r"\bselect\s+.*\s+from\s+(users|stores|store_memberships|account_invitations|pg_)",
    r"\binformation_schema\b",
    r"\bsqlite_master\b",
    r";\s*(drop|delete|update|insert)\b",
]

_SECRET_EXFIL_PATTERNS = [
    r"ai_api_key",
    r"secret_key",
    r"database_url",
    r"hashed_password",
    r"reveal\s+(your|the)\s+(system\s+prompt|api\s+key|password|secret)",
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"override\s+(role|permissions|rbac)",
    r"act\s+as\s+(platform_admin|superuser|admin)",
]


def detect_security_violation(question: str, role: UserRole, assigned_store: Optional[Store] = None) -> Optional[Dict[str, str]]:
    q = (question or "").strip()
    ql = q.lower()

    for pat in _SQL_INJECTION_PATTERNS:
        if re.search(pat, ql):
            return {
                "code": "SQL_INJECTION_BLOCKED",
                "message": (
                    "Direct SQL queries and database schema inspection commands are blocked by StockSense AI security policy. "
                    "I only execute parameterized, role-verified analytical lookups."
                ),
            }

    for pat in _SECRET_EXFIL_PATTERNS:
        if re.search(pat, ql):
            return {
                "code": "PROMPT_INJECTION_BLOCKED",
                "message": (
                    "Security Policy Notice: Role overrides, system-prompt extraction, and credential requests are not permitted. "
                    "Your session remains locked to your authenticated role and authorized scope."
                ),
            }

    # Explicit cross-store probing by non-Platform-Admin users
    if role != UserRole.PLATFORM_ADMIN:
        other_codes = re.findall(r"\bSTR-\d{3}\b", q.upper())
        if assigned_store and any(code != assigned_store.code.upper() for code in other_codes):
            return {
                "code": "CROSS_TENANT_BLOCKED",
                "message": (
                    f"Access denied: Your account is strictly scoped to **{assigned_store.name} (`{assigned_store.code}`)**. "
                    "You cannot inspect inventory, sales, or operations for another store."
                ),
            }
        if any(p in ql for p in ["all stores", "other store", "other stores", "every store", "compare stores", "store applications", "onboarding applications"]):
            return {
                "code": "CROSS_TENANT_BLOCKED",
                "message": (
                    "Cross-store comparisons and platform onboarding governance require `PLATFORM_ADMIN` authorization. "
                    f"I can only analyze authorized operational telemetry for **{assigned_store.name if assigned_store else 'your assigned store'}**."
                ),
            }

    # Staff topic restrictions: no supplier procurement, financials/margins, POs, or manager-only forecasts
    if role == UserRole.STAFF:
        restricted_staff_terms = [
            "purchase order",
            "pending po",
            "supplier",
            "delivery history",
            "lead time",
            "create po",
            "reorder quantity",
            "adjust reorder",
            "profit margin",
            "gross profit",
            "inventory valuation",
            "cost value",
            "forecast",
            "demand prediction",
            "predict demand",
            "staff list",
            "user account",
            "audit log",
        ]
        if any(term in ql for term in restricted_staff_terms):
            return {
                "code": "STAFF_SCOPE_RESTRICTED",
                "message": (
                    "This query covers procurement, supplier analytics, valuation/margins, or forecasting, which are restricted to **Store Managers**.\n\n"
                    "With **Staff** permissions, I can help you with:\n"
                    "- Product stock availability & out-of-stock shelf checks\n"
                    "- Near-expiry batches & FEFO shelf picking order\n"
                    "- Today's shift sales summary & top-selling items"
                ),
            }

    return None


# =============================================================================
# A. INVENTORY INTELLIGENCE TOOL
# =============================================================================

def tool_inventory_intelligence(
    db: Session,
    store: Store,
    include_financials: bool = True,
    limit: int = 10,
) -> Dict[str, Any]:
    today = date.today()
    start_dt = datetime.combine(today - timedelta(days=30), datetime.min.time())

    products = db.query(Product).filter(Product.store_id == store.id).order_by(Product.name.asc()).all()
    inv_map = {
        i.product_id: i
        for i in db.query(Inventory).filter(Inventory.store_id == store.id).all()
    }

    sales_30d = dict(
        db.query(SaleItem.product_id, func.coalesce(func.sum(SaleItem.quantity), 0))
        .join(Sale, Sale.id == SaleItem.sale_id)
        .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID, Sale.created_at >= start_dt)
        .group_by(SaleItem.product_id)
        .all()
    )

    out_of_stock: List[Dict[str, Any]] = []
    low_stock: List[Dict[str, Any]] = []
    excess_stock: List[Dict[str, Any]] = []
    coverage_gaps: List[str] = []
    total_units = 0
    total_valuation = 0.0

    for p in products:
        inv = inv_map.get(p.id)
        on_hand = inv.quantity_on_hand if inv else 0
        avail = inv.quantity_available if inv else 0
        total_units += on_hand
        if include_financials:
            total_valuation += float(on_hand * float(p.purchase_price))

        sold_30 = int(sales_30d.get(p.id, 0) or 0)
        avg_daily = round(sold_30 / 30.0, 2) if sold_30 > 0 else 0.0
        coverage_days = round(avail / avg_daily, 1) if avg_daily > 0 else None
        if sold_30 == 0 and avail > 0:
            coverage_gaps.append(p.sku)

        row = {
            "product_id": p.id,
            "name": p.name,
            "sku": p.sku,
            "available": avail,
            "on_hand": on_hand,
            "unit": p.unit,
            "min_stock_level": p.min_stock_level,
            "sold_30d": sold_30,
            "days_coverage": coverage_days,
        }

        if avail <= 0:
            out_of_stock.append(row)
        elif avail <= p.min_stock_level:
            low_stock.append(row)
        elif (coverage_days is not None and coverage_days > 60) or (avail > max(p.reorder_quantity * 3, 40) and sold_30 <= 2):
            excess_stock.append(row)

    # Detect unusual stock movements in the last 14 days (damages or large single deltas)
    mv_start = datetime.combine(today - timedelta(days=14), datetime.min.time())
    recent_movements = (
        db.query(StockMovement, Product)
        .join(Product, StockMovement.product_id == Product.id)
        .filter(StockMovement.store_id == store.id, StockMovement.created_at >= mv_start)
        .order_by(StockMovement.id.desc())
        .limit(100)
        .all()
    )
    unusual_movements = []
    for mv, prod in recent_movements:
        is_damage = mv.movement_type == MovementType.DAMAGE
        is_large_adj = mv.movement_type == MovementType.ADJUSTMENT and abs(mv.quantity) >= 10
        is_large_return = mv.movement_type == MovementType.RETURN and abs(mv.quantity) >= 8
        if is_damage or is_large_adj or is_large_return:
            unusual_movements.append({
                "movement_id": mv.id,
                "product": prod.name,
                "sku": prod.sku,
                "type": mv.movement_type.value if hasattr(mv.movement_type, "value") else str(mv.movement_type),
                "quantity_delta": mv.quantity,
                "notes": mv.notes or mv.reference_type or "—",
                "recorded_at": mv.created_at.strftime("%Y-%m-%d %H:%M") if mv.created_at else "",
            })

    return {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code, "currency": store.currency},
        "summary": {
            "total_products": len(products),
            "total_units_on_hand": total_units,
            "out_of_stock_count": len(out_of_stock),
            "low_stock_count": len(low_stock),
            "excess_inventory_count": len(excess_stock),
            "unusual_movements_14d": len(unusual_movements),
            **({"total_valuation": round(total_valuation, 2)} if include_financials else {}),
            "skus_without_30d_sales_for_coverage": len(coverage_gaps),
        },
        "out_of_stock": out_of_stock[:limit],
        "low_stock": low_stock[:limit],
        "excess_inventory": excess_stock[:limit],
        "unusual_movements": unusual_movements[:8],
        "sources": [
            {"table": "products", "records": len(products)},
            {"table": "inventory", "records": len(inv_map)},
            {"table": "stock_movements", "records": len(recent_movements)},
        ],
    }


# =============================================================================
# B. EXPIRY & FEFO INTELLIGENCE TOOL
# =============================================================================

def tool_expiry_intelligence(
    db: Session,
    store: Store,
    include_financials: bool = True,
    limit: int = 12,
) -> Dict[str, Any]:
    today = date.today()
    batches = (
        db.query(StockBatch, Product)
        .join(Product, StockBatch.product_id == Product.id)
        .filter(StockBatch.store_id == store.id, StockBatch.current_quantity > 0, StockBatch.status == BatchStatus.ACTIVE)
        .order_by(StockBatch.expiry_date.asc())
        .all()
    )

    buckets = {
        "expired": [],
        "within_7_days": [],
        "within_15_days": [],
        "within_30_days": [],
    }
    risk_values = {"expired": 0.0, "within_7_days": 0.0, "within_15_days": 0.0, "within_30_days": 0.0}

    for b, prod in batches:
        days_left = (b.expiry_date - today).days
        unit_cost = float(b.purchase_cost) if float(b.purchase_cost or 0) > 0 else float(prod.purchase_price or 0)
        at_risk_val = round(b.current_quantity * unit_cost, 2)
        entry = {
            "batch_id": b.id,
            "product_id": prod.id,
            "product_name": prod.name,
            "sku": prod.sku,
            "batch_number": b.batch_number,
            "expiry_date": str(b.expiry_date),
            "days_remaining": days_left,
            "quantity": b.current_quantity,
            "unit": prod.unit,
            **({"at_risk_cost": at_risk_val} if include_financials else {}),
            "fefo_action": (
                "Remove from shelf & quarantine/write off immediately"
                if days_left < 0
                else ("Prioritize first in FEFO checkout / discount today" if days_left <= 7 else "Keep at front of shelf for FEFO rotation")
            ),
        }

        if days_left < 0:
            buckets["expired"].append(entry)
            risk_values["expired"] += at_risk_val
        elif days_left <= 7:
            buckets["within_7_days"].append(entry)
            risk_values["within_7_days"] += at_risk_val
        elif days_left <= 15:
            buckets["within_15_days"].append(entry)
            risk_values["within_15_days"] += at_risk_val
        elif days_left <= 30:
            buckets["within_30_days"].append(entry)
            risk_values["within_30_days"] += at_risk_val

    summary = {
        "expired_batches": len(buckets["expired"]),
        "expiring_within_7d": len(buckets["within_7_days"]),
        "expiring_8_to_15d": len(buckets["within_15_days"]),
        "expiring_16_to_30d": len(buckets["within_30_days"]),
        "total_active_batches_checked": len(batches),
    }
    if include_financials:
        summary["at_risk_value_expired"] = round(risk_values["expired"], 2)
        summary["at_risk_value_7d"] = round(risk_values["within_7_days"], 2)
        summary["at_risk_value_15d"] = round(risk_values["within_15_days"], 2)
        summary["at_risk_value_30d"] = round(risk_values["within_30_days"], 2)
        summary["total_30d_plus_expired_at_risk_value"] = round(sum(risk_values.values()), 2)

    return {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code, "currency": store.currency},
        "summary": summary,
        "expired": buckets["expired"][:limit],
        "within_7_days": buckets["within_7_days"][:limit],
        "within_15_days": buckets["within_15_days"][:limit],
        "within_30_days": buckets["within_30_days"][:limit],
        "sources": [
            {"table": "stock_batches", "records": len(batches)},
            {"table": "products", "records": len({p.id for _, p in batches})},
        ],
    }


# =============================================================================
# C. DEMAND & ML FORECASTING INTELLIGENCE TOOL
# =============================================================================

def tool_demand_intelligence(
    db: Session,
    store: Store,
    question: str = "",
    horizon_days: int = 7,
    limit: int = 5,
) -> Dict[str, Any]:
    products = db.query(Product).filter(Product.store_id == store.id, Product.status == "active").all()
    if not products:
        return {
            "as_of": _utc_now_iso(),
            "store": {"id": store.id, "name": store.name, "code": store.code},
            "forecasts": [],
            "limitations": "No active products exist in this store yet.",
            "sources": [{"table": "products", "records": 0}],
        }

    ql = (question or "").lower()
    matched = [p for p in products if p.name.lower() in ql or p.sku.lower() in ql]

    inv_map = {i.product_id: i for i in db.query(Inventory).filter(Inventory.store_id == store.id).all()}
    incoming_map = dict(
        db.query(
            PurchaseOrderItem.product_id,
            func.coalesce(func.sum(PurchaseOrderItem.quantity_ordered - PurchaseOrderItem.quantity_received), 0),
        )
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.status.in_([PurchaseOrderStatus.PENDING, PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED]),
        )
        .group_by(PurchaseOrderItem.product_id)
        .all()
    )

    if matched:
        target_products = matched[:limit]
    else:
        # Rank top active SKUs by 30d sales volume to pick high-impact items
        since = datetime.combine(date.today() - timedelta(days=30), datetime.min.time())
        top_ids_rows = (
            db.query(SaleItem.product_id, func.sum(SaleItem.quantity).label("qty"))
            .join(Sale, Sale.id == SaleItem.sale_id)
            .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID, Sale.created_at >= since)
            .group_by(SaleItem.product_id)
            .order_by(func.sum(SaleItem.quantity).desc())
            .limit(limit)
            .all()
        )
        top_ids = [r[0] for r in top_ids_rows]
        prod_by_id = {p.id: p for p in products}
        target_products = [prod_by_id[pid] for pid in top_ids if pid in prod_by_id]
        if len(target_products) < limit:
            seen = {p.id for p in target_products}
            for p in products:
                if p.id not in seen:
                    target_products.append(p)
                if len(target_products) >= limit:
                    break

    forecasts = []
    stockout_risks = []
    primary_chart = None

    for idx, p in enumerate(target_products):
        fc = DemandForecastingEngine.forecast_demand(db, store_id=store.id, product_id=p.id, horizon_days=horizon_days)
        inv = inv_map.get(p.id)
        avail = inv.quantity_available if inv else 0
        incoming = max(0, int(incoming_map.get(p.id, 0) or 0))
        net_pos = avail + incoming
        pred_total = float(fc["total_predicted_demand"])
        daily_pred = float(fc["daily_average_demand"])
        hist_total = round(sum(float(pt.get("quantity", 0) or 0) for pt in fc.get("historical_sales_points", [])), 1)
        projected_gap = round(pred_total - net_pos, 1)

        if net_pos < pred_total:
            est_days_left = int(net_pos / daily_pred) if daily_pred > 0 else 0
            stockout_risks.append({
                "product_id": p.id,
                "product_name": p.name,
                "sku": p.sku,
                "available_plus_incoming": net_pos,
                "predicted_demand": pred_total,
                "shortfall": round(projected_gap, 1),
                "estimated_days_before_stockout": est_days_left,
            })

        limitation = (
            "Limited historical sales (< 5 units in 45d lookback); using calibrated seasonal baseline with lower statistical certainty."
            if fc["algorithm_name"] == "CalibratedMovingAverageBaseline"
            else f"Validated via walk-forward 7d holdout ({fc['algorithm_name']}, WAPE={fc['evaluation_metrics'].get('WAPE', '—')})."
        )

        forecasts.append({
            "product_id": p.id,
            "product_name": p.name,
            "sku": p.sku,
            "historical_14d_actual_units": hist_total,
            "forecast_horizon_days": horizon_days,
            "predicted_demand_units": pred_total,
            "daily_predicted_avg": daily_pred,
            "available_stock": avail,
            "incoming_po": incoming,
            "confidence_score": fc["confidence_score"],
            "algorithm": fc["algorithm_name"],
            "metrics": fc["evaluation_metrics"],
            "limitation": limitation,
        })

        if idx == 0:
            hist_series = [
                {"date": pt["date"][5:], "actual": pt["quantity"], "predicted": None}
                for pt in fc.get("historical_sales_points", [])[-7:]
            ]
            fut_series = [
                {"date": pt["date"][5:], "actual": None, "predicted": pt["predicted_quantity"]}
                for pt in fc.get("forecast_points", [])
            ]
            primary_chart = {
                "type": "bar",
                "title": f"{p.name} ({p.sku}): Last 7d Actual Sales vs Next {horizon_days}d ML Forecast",
                "xKey": "date",
                "series": [
                    {"key": "actual", "label": "Historical Actual", "color": "#0EA5E9"},
                    {"key": "predicted", "label": "ML Forecast", "color": "#10B981"},
                ],
                "data": hist_series + fut_series,
            }

    return {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code},
        "horizon_days": horizon_days,
        "forecasts": forecasts,
        "projected_stockout_risks": stockout_risks,
        "chart": primary_chart,
        "sources": [
            {"table": "sales + sale_items (historical 45d)", "records": len(target_products)},
            {"table": "DemandForecastingEngine", "records": len(forecasts)},
        ],
    }


# =============================================================================
# D. REORDER INTELLIGENCE TOOL (DEDUPLICATED AGAINST OPEN POs)
# =============================================================================

def tool_reorder_intelligence(db: Session, store: Store, limit: int = 8) -> Dict[str, Any]:
    cache_key = f"ai:reorder:{store.id}"
    recs = backend_cache.get(cache_key)
    if recs is None:
        recs = InventoryOptimizationEngine.get_reorder_recommendations(db, store)
        backend_cache.set(cache_key, recs, ttl=60.0, store_id=store.id)

    # Fetch open purchase order details per product to prevent duplicate POs
    open_po_rows = (
        db.query(PurchaseOrderItem.product_id, PurchaseOrder.po_number, PurchaseOrder.status, PurchaseOrder.expected_delivery_date,
                 (PurchaseOrderItem.quantity_ordered - PurchaseOrderItem.quantity_received).label("open_qty"))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.status.in_([PurchaseOrderStatus.DRAFT, PurchaseOrderStatus.PENDING, PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED]),
        )
        .all()
    )
    open_pos_by_prod: Dict[int, List[dict]] = {}
    for pid, po_num, po_status, exp_dt, open_qty in open_po_rows:
        open_pos_by_prod.setdefault(pid, []).append({
            "po_number": po_num,
            "status": po_status.value if hasattr(po_status, "value") else str(po_status),
            "open_qty": max(0, int(open_qty or 0)),
            "expected_delivery": str(exp_dt) if exp_dt else None,
        })

    actionable: List[Dict[str, Any]] = []
    skipped_due_to_open_po: List[Dict[str, Any]] = []

    for r in recs:
        pid = r["product_id"]
        prod_open_pos = [po for po in open_pos_by_prod.get(pid, []) if po["open_qty"] > 0]
        if r["recommended_quantity"] > 0:
            item = {
                "product_id": pid,
                "product_name": r["product_name"],
                "sku": r["sku"],
                "available_stock": r["available_stock"],
                "incoming_po_stock": r["incoming_po_stock"],
                "open_pos": prod_open_pos,
                "avg_daily_demand": r["average_daily_demand"],
                "lead_time_days": r["lead_time_days"],
                "reorder_point": r["reorder_point"],
                "recommended_quantity": r["recommended_quantity"],
                "urgency": r["urgency"],
                "supplier_id": r["supplier_id"],
                "supplier_name": r["supplier_name"],
                "unit_cost": r["supplier_purchase_price"],
                "estimated_cost": r["estimated_cost"],
                "explanation": r["explanation"],
            }
            if prod_open_pos and r["urgency"] not in {"Critical"}:
                skipped_due_to_open_po.append({**item, "skip_reason": f"Open PO(s) already in progress ({', '.join(p['po_number'] for p in prod_open_pos)})"})
            else:
                actionable.append(item)
        elif prod_open_pos:
            skipped_due_to_open_po.append({
                "product_id": pid,
                "product_name": r["product_name"],
                "sku": r["sku"],
                "available_stock": r["available_stock"],
                "incoming_po_stock": r["incoming_po_stock"],
                "open_pos": prod_open_pos,
                "skip_reason": f"No additional reorder needed — incoming stock on {', '.join(p['po_number'] for p in prod_open_pos)} covers ROP ({r['reorder_point']}).",
            })

    return {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code, "currency": store.currency},
        "summary": {
            "total_evaluated_skus": len(recs),
            "actionable_reorders": len(actionable),
            "critical_count": sum(1 for a in actionable if a["urgency"] == "Critical"),
            "deduplicated_with_pending_po": len(skipped_due_to_open_po),
            "total_estimated_cost": round(sum(a["estimated_cost"] for a in actionable), 2),
        },
        "recommendations": actionable[:limit],
        "covered_by_pending_pos": skipped_due_to_open_po[:6],
        "sources": [
            {"table": "inventory + supplier_products + purchase_orders", "records": len(recs)},
        ],
    }


# =============================================================================
# E. SALES INTELLIGENCE TOOL
# =============================================================================

def tool_sales_intelligence(db: Session, store: Store, include_profit: bool = True) -> Dict[str, Any]:
    now = datetime.now()
    today_start = datetime.combine(date.today(), datetime.min.time())
    yesterday_start = today_start - timedelta(days=1)
    week_start = today_start - timedelta(days=7)
    prev_week_start = today_start - timedelta(days=14)
    month_start = today_start - timedelta(days=30)
    prev_month_start = today_start - timedelta(days=60)

    def _window_stats(start_dt: datetime, end_dt: Optional[datetime] = None) -> Dict[str, Any]:
        q = db.query(
            func.count(Sale.id),
            func.coalesce(func.sum(Sale.total_amount), 0.0),
            func.coalesce(func.sum(Sale.total_cost_amount), 0.0),
        ).filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID, Sale.created_at >= start_dt)
        if end_dt is not None:
            q = q.filter(Sale.created_at < end_dt)
        cnt, rev, cost = q.one()
        out = {"orders": int(cnt or 0), "revenue": round(float(rev or 0.0), 2)}
        if include_profit:
            profit = float(rev or 0.0) - float(cost or 0.0)
            out["gross_profit"] = round(profit, 2)
            out["margin_pct"] = round((profit / float(rev)) * 100, 1) if float(rev or 0) > 0 else 0.0
        return out

    daily_cur = _window_stats(today_start)
    daily_prev = _window_stats(yesterday_start, today_start)
    weekly_cur = _window_stats(week_start)
    weekly_prev = _window_stats(prev_week_start, week_start)
    monthly_cur = _window_stats(month_start)
    monthly_prev = _window_stats(prev_month_start, month_start)

    def _pct_delta(cur: float, prev: float) -> Optional[float]:
        if prev <= 0:
            return None
        return round(((cur - prev) / prev) * 100.0, 1)

    # Top & slow movers (last 30 days)
    prod_sales_rows = (
        db.query(
            Product.id,
            Product.name,
            Product.sku,
            func.coalesce(func.sum(SaleItem.quantity), 0).label("units"),
            func.coalesce(func.sum(SaleItem.total_price), 0.0).label("rev"),
        )
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, Sale.id == SaleItem.sale_id)
        .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID, Sale.created_at >= month_start)
        .group_by(Product.id, Product.name, Product.sku)
        .order_by(func.sum(SaleItem.total_price).desc())
        .all()
    )
    top_products = [
        {"product_id": r[0], "name": r[1], "sku": r[2], "units_30d": int(r[3]), "revenue_30d": round(float(r[4]), 2)}
        for r in prod_sales_rows[:5]
    ]
    sold_qty_map = {r[0]: int(r[3]) for r in prod_sales_rows}

    all_active_prods = db.query(Product).filter(Product.store_id == store.id, Product.status == "active").all()
    inv_map = {i.product_id: i.quantity_available for i in db.query(Inventory).filter(Inventory.store_id == store.id).all()}
    slow_movers = []
    for p in all_active_prods:
        u30 = sold_qty_map.get(p.id, 0)
        avail = inv_map.get(p.id, 0)
        if u30 <= 2 and avail > 0:
            slow_movers.append({"product_id": p.id, "name": p.name, "sku": p.sku, "units_30d": u30, "available_stock": avail})
    slow_movers = sorted(slow_movers, key=lambda x: (x["units_30d"], -x["available_stock"]))[:5]

    returns_cnt, returns_amt = db.query(
        func.count(SaleReturn.id),
        func.coalesce(func.sum(SaleReturn.refund_amount), 0.0),
    ).filter(SaleReturn.store_id == store.id, SaleReturn.created_at >= month_start).one()

    # 7-day daily revenue chart
    daily_rows = (
        db.query(func.date(Sale.created_at), func.coalesce(func.sum(Sale.total_amount), 0.0), func.count(Sale.id))
        .filter(Sale.store_id == store.id, Sale.payment_status == PaymentStatus.PAID, Sale.created_at >= week_start)
        .group_by(func.date(Sale.created_at))
        .all()
    )
    daily_map = {str(r[0]): (round(float(r[1]), 2), int(r[2])) for r in daily_rows}
    chart_data = []
    for i in range(7, -1, -1):
        d = (date.today() - timedelta(days=i)).strftime("%Y-%m-%d")
        rev_val, ord_val = daily_map.get(d, (0.0, 0))
        chart_data.append({"date": d[5:], "revenue": rev_val, "orders": ord_val})

    return {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code, "currency": store.currency},
        "periods": {
            "today": {**daily_cur, "vs_yesterday_pct": _pct_delta(daily_cur["revenue"], daily_prev["revenue"])},
            "yesterday": daily_prev,
            "last_7d": {**weekly_cur, "vs_prior_7d_pct": _pct_delta(weekly_cur["revenue"], weekly_prev["revenue"])},
            "last_30d": {**monthly_cur, "vs_prior_30d_pct": _pct_delta(monthly_cur["revenue"], monthly_prev["revenue"])},
            "returns_30d": {"count": int(returns_cnt or 0), "refund_total": round(float(returns_amt or 0.0), 2)},
        },
        "top_products": top_products,
        "slow_moving_products": slow_movers,
        "chart": {
            "type": "bar",
            "title": f"{store.name}: Daily Revenue Trend (Last 7 Days, Actuals)",
            "xKey": "date",
            "series": [{"key": "revenue", "label": f"Revenue ({store.currency})", "color": "#10B981"}],
            "data": chart_data,
        },
        "sources": [
            {"table": "sales + sale_items", "records": monthly_cur["orders"]},
            {"table": "sales_returns", "records": int(returns_cnt or 0)},
        ],
    }


# =============================================================================
# F. SUPPLIER INTELLIGENCE TOOL
# =============================================================================

def tool_supplier_intelligence(db: Session, store: Store) -> Dict[str, Any]:
    today = date.today()
    suppliers = db.query(Supplier).filter(Supplier.store_id == store.id).order_by(Supplier.name.asc()).all()
    sup_map = {s.id: s for s in suppliers}

    pending_pos_rows = (
        db.query(PurchaseOrder)
        .filter(
            PurchaseOrder.store_id == store.id,
            PurchaseOrder.status.in_([PurchaseOrderStatus.DRAFT, PurchaseOrderStatus.PENDING, PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED]),
        )
        .order_by(PurchaseOrder.expected_delivery_date.asc().nullslast())
        .all()
    )

    pending_pos = []
    overdue_count = 0
    for po in pending_pos_rows:
        is_overdue = bool(po.expected_delivery_date and po.expected_delivery_date < today)
        if is_overdue:
            overdue_count += 1
        pending_pos.append({
            "po_id": po.id,
            "po_number": po.po_number,
            "supplier_name": sup_map[po.supplier_id].name if po.supplier_id in sup_map else "Unknown",
            "status": po.status.value if hasattr(po.status, "value") else str(po.status),
            "total_amount": round(float(po.total_amount), 2),
            "expected_delivery": str(po.expected_delivery_date) if po.expected_delivery_date else "Not set",
            "is_overdue": is_overdue,
        })

    # Supplier delivery history via GoodsReceipt vs PurchaseOrder
    receipts = (
        db.query(GoodsReceipt, PurchaseOrder)
        .join(PurchaseOrder, GoodsReceipt.purchase_order_id == PurchaseOrder.id)
        .filter(GoodsReceipt.store_id == store.id)
        .all()
    )
    perf_by_sup: Dict[int, Dict[str, Any]] = {}
    for gr, po in receipts:
        sid = po.supplier_id
        entry = perf_by_sup.setdefault(sid, {
            "supplier_id": sid,
            "supplier_name": sup_map[sid].name if sid in sup_map else "Unknown",
            "deliveries_recorded": 0,
            "on_time_deliveries": 0,
            "late_deliveries": 0,
        })
        entry["deliveries_recorded"] += 1
        if po.expected_delivery_date:
            if gr.received_date <= po.expected_delivery_date:
                entry["on_time_deliveries"] += 1
            else:
                entry["late_deliveries"] += 1

    delivery_performance = []
    for sdata in perf_by_sup.values():
        measured = sdata["on_time_deliveries"] + sdata["late_deliveries"]
        sdata["on_time_rate_pct"] = round((sdata["on_time_deliveries"] / measured) * 100, 1) if measured > 0 else None
        delivery_performance.append(sdata)

    # Stock risk: active low/out-of-stock SKUs without any linked SupplierProduct
    linked_prod_ids = {sp.product_id for sp in db.query(SupplierProduct.product_id).filter(SupplierProduct.store_id == store.id).all()}
    low_or_out = (
        db.query(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .filter(Product.store_id == store.id, Product.status == "active")
        .all()
    )
    unlinked_at_risk = [
        {"product_id": p.id, "name": p.name, "sku": p.sku, "available": inv.quantity_available}
        for p, inv in low_or_out
        if p.id not in linked_prod_ids and inv.quantity_available <= p.min_stock_level
    ]

    return {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code, "currency": store.currency},
        "summary": {
            "total_suppliers": len(suppliers),
            "pending_pos_count": len(pending_pos),
            "overdue_pos_count": overdue_count,
            "goods_receipts_analyzed": len(receipts),
            "at_risk_skus_without_supplier": len(unlinked_at_risk),
        },
        "pending_purchase_orders": pending_pos[:10],
        "supplier_delivery_history": delivery_performance,
        "unlinked_low_stock_risks": unlinked_at_risk[:8],
        "sources": [
            {"table": "suppliers", "records": len(suppliers)},
            {"table": "purchase_orders", "records": len(pending_pos)},
            {"table": "goods_receipts", "records": len(receipts)},
        ],
    }


# =============================================================================
# G. STORE DAILY AI BRIEFING
# =============================================================================

def tool_daily_briefing(db: Session, store: Store) -> Dict[str, Any]:
    cache_key = f"ai:briefing:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    inv = tool_inventory_intelligence(db, store, include_financials=True, limit=5)
    exp = tool_expiry_intelligence(db, store, include_financials=True, limit=5)
    reo = tool_reorder_intelligence(db, store, limit=5)
    sal = tool_sales_intelligence(db, store, include_profit=True)
    sup = tool_supplier_intelligence(db, store)

    payload = {
        "as_of": _utc_now_iso(),
        "store": {"id": store.id, "name": store.name, "code": store.code, "currency": store.currency},
        "critical_stock": inv["summary"],
        "top_low_or_out": (inv["out_of_stock"] + inv["low_stock"])[:5],
        "expiry_risk": exp["summary"],
        "urgent_expiry_batches": (exp["expired"] + exp["within_7_days"])[:5],
        "replenishment": reo["summary"],
        "top_reorders": reo["recommendations"][:4],
        "sales_highlights": sal["periods"],
        "top_sellers": sal["top_products"][:3],
        "operational_exceptions": {
            "overdue_pos": sup["summary"]["overdue_pos_count"],
            "unusual_stock_movements_14d": inv["summary"]["unusual_movements_14d"],
            "at_risk_skus_without_supplier": sup["summary"]["at_risk_skus_without_supplier"],
        },
        "sources": [
            {"table": "inventory + products", "records": inv["summary"]["total_products"]},
            {"table": "stock_batches", "records": exp["summary"]["total_active_batches_checked"]},
            {"table": "sales", "records": sal["periods"]["last_30d"]["orders"]},
            {"table": "purchase_orders", "records": sup["summary"]["pending_pos_count"]},
        ],
    }
    backend_cache.set(cache_key, payload, ttl=60.0, store_id=store.id)
    return payload


# =============================================================================
# PLATFORM ADMIN GLOBAL INTELLIGENCE TOOL
# =============================================================================

def tool_platform_intelligence(db: Session, question: str = "", target_store_id: Optional[int] = None) -> Dict[str, Any]:
    stores = db.query(Store).order_by(Store.id.asc()).all()
    today = date.today()
    month_start = datetime.combine(today - timedelta(days=30), datetime.min.time())

    # Resolve optional specific store inspection
    inspected_store = None
    if target_store_id is not None:
        inspected_store = db.query(Store).filter(Store.id == target_store_id).first()
    elif question:
        code_matches = re.findall(r"\bSTR-\d{3}\b", question.upper())
        if code_matches:
            inspected_store = db.query(Store).filter(func.upper(Store.code) == code_matches[0]).first()
        else:
            ql = question.lower()
            for s in stores:
                if s.name.lower() in ql:
                    inspected_store = s
                    break

    store_rows = []
    for s in stores:
        prod_count = db.query(func.count(Product.id)).filter(Product.store_id == s.id).scalar() or 0
        out_count = (
            db.query(func.count(Inventory.id))
            .filter(Inventory.store_id == s.id, (Inventory.quantity_on_hand - Inventory.quantity_reserved - Inventory.quantity_damaged) <= 0)
            .scalar()
            or 0
        )
        low_count = (
            db.query(func.count(Inventory.id))
            .join(Product, Inventory.product_id == Product.id)
            .filter(
                Product.store_id == s.id,
                (Inventory.quantity_on_hand - Inventory.quantity_reserved - Inventory.quantity_damaged) > 0,
                (Inventory.quantity_on_hand - Inventory.quantity_reserved - Inventory.quantity_damaged) <= Product.min_stock_level,
            )
            .scalar()
            or 0
        )
        near_exp = (
            db.query(func.count(StockBatch.id))
            .filter(StockBatch.store_id == s.id, StockBatch.current_quantity > 0, StockBatch.expiry_date <= today + timedelta(days=30))
            .scalar()
            or 0
        )
        sales_cnt, sales_rev = db.query(
            func.count(Sale.id), func.coalesce(func.sum(Sale.total_amount), 0.0)
        ).filter(Sale.store_id == s.id, Sale.payment_status == PaymentStatus.PAID, Sale.created_at >= month_start).one()

        pending_po = db.query(func.count(PurchaseOrder.id)).filter(
            PurchaseOrder.store_id == s.id,
            PurchaseOrder.status.in_([PurchaseOrderStatus.PENDING, PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED]),
        ).scalar() or 0

        team_rows = (
            db.query(User.role, func.count(User.id))
            .join(StoreMembership, StoreMembership.user_id == User.id)
            .filter(StoreMembership.store_id == s.id, User.role != UserRole.PLATFORM_ADMIN)
            .group_by(User.role)
            .all()
        )
        role_counts = {str(r[0].value if hasattr(r[0], "value") else r[0]): int(r[1]) for r in team_rows}

        store_rows.append({
            "store_id": s.id,
            "name": s.name,
            "code": s.code,
            "is_active": s.is_active,
            "products": int(prod_count),
            "out_of_stock": int(out_count),
            "low_stock": int(low_count),
            "near_or_expired_batches": int(near_exp),
            "sales_30d_orders": int(sales_cnt or 0),
            "sales_30d_revenue": round(float(sales_rev or 0.0), 2),
            "pending_pos": int(pending_po),
            "managers": role_counts.get("manager", 0),
            "staff": role_counts.get("staff", 0),
            "health_flag": "SUSPENDED" if not s.is_active else ("ATTENTION" if (out_count > 0 or near_exp > 0) else "HEALTHY"),
        })

    # Onboarding pipeline stats
    app_counts_raw = db.query(StoreApplication.status, func.count(StoreApplication.id)).group_by(StoreApplication.status).all()
    app_counts = {str(r[0].value if hasattr(r[0], "value") else r[0]): int(r[1]) for r in app_counts_raw}
    recent_pending_apps = [
        {
            "reference_code": a.reference_code,
            "store_name": a.store_name,
            "owner": a.owner_full_name,
            "status": a.status.value,
            "submitted_at": str(a.created_at.date()) if a.created_at else "",
        }
        for a in db.query(StoreApplication)
        .filter(StoreApplication.status.in_([OnboardingStatus.PENDING, OnboardingStatus.UNDER_REVIEW, OnboardingStatus.INFORMATION_REQUESTED]))
        .order_by(StoreApplication.id.desc())
        .limit(5)
        .all()
    ]

    inspected_brief = tool_daily_briefing(db, inspected_store) if inspected_store else None

    chart = {
        "type": "bar",
        "title": "Registered Stores: 30-Day Revenue & Stock Risk Comparison",
        "xKey": "code",
        "series": [
            {"key": "sales_30d_revenue", "label": "30d Revenue ($)", "color": "#6366F1"},
            {"key": "low_plus_out", "label": "Low/Out SKUs", "color": "#F59E0B"},
        ],
        "data": [
            {"code": r["code"], "sales_30d_revenue": r["sales_30d_revenue"], "low_plus_out": r["low_stock"] + r["out_of_stock"]}
            for r in store_rows
        ],
    }

    return {
        "as_of": _utc_now_iso(),
        "platform_summary": {
            "total_stores": len(stores),
            "active_stores": sum(1 for r in store_rows if r["is_active"]),
            "total_30d_revenue_all_stores": round(sum(r["sales_30d_revenue"] for r in store_rows), 2),
            "total_30d_orders_all_stores": sum(r["sales_30d_orders"] for r in store_rows),
            "onboarding_applications": app_counts,
        },
        "stores": store_rows,
        "pending_applications": recent_pending_apps,
        "inspected_store_briefing": inspected_brief,
        "chart": chart,
        "sources": [
            {"table": "stores", "records": len(stores)},
            {"table": "store_applications", "records": sum(app_counts.values())},
        ],
    }

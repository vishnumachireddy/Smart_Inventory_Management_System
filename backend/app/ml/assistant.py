import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.auth import User, Store, StoreMembership, UserRole, AuditLog
from app.models.catalog import Product
from app.models.inventory import StockBatch, BatchStatus
from app.models.purchase import PurchaseOrder
from app.models.intelligence import AIConversation, AIMessage, AIPendingAction
from app.schemas.purchase import PurchaseOrderCreate, PurchaseOrderItemCreate
from app.services.purchase_service import PurchaseService
from app.services.analytics_service import AnalyticsService
from app.core.cache import backend_cache
from app.ml.llm_provider import get_provider_status, synthesize_grounded_response
from app.ml.copilot_tools import (
    detect_security_violation,
    tool_inventory_intelligence,
    tool_expiry_intelligence,
    tool_demand_intelligence,
    tool_reorder_intelligence,
    tool_sales_intelligence,
    tool_supplier_intelligence,
    tool_daily_briefing,
    tool_platform_intelligence,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _create_pending_action(
    db: Session,
    user: User,
    store: Optional[Store],
    conversation_id: Optional[int],
    action_type: str,
    title: str,
    summary: str,
    affected_records: List[Dict[str, Any]],
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    token = f"ACT-{secrets.token_hex(8).upper()}"
    pending = AIPendingAction(
        action_token=token,
        conversation_id=conversation_id,
        user_id=user.id,
        store_id=store.id if store else None,
        action_type=action_type,
        status="pending",
        title=title,
        summary=summary,
        affected_records=affected_records,
        payload=payload,
        expires_at=_utc_now() + timedelta(minutes=30),
    )
    db.add(pending)
    db.flush()
    return {
        "action_token": token,
        "action_type": action_type,
        "status": "pending",
        "title": title,
        "summary": summary,
        "affected_records": affected_records,
        "expires_at": pending.expires_at.isoformat(),
    }


def _classify_intent(question: str, role: UserRole) -> str:
    q = (question or "").lower()
    if role == UserRole.PLATFORM_ADMIN:
        if any(w in q for w in ["application", "onboarding", "pending store", "approve"]):
            return "platform_onboarding"
        if any(w in q for w in ["report", "export summary"]):
            return "platform_report"
        return "platform_overview"

    if any(w in q for w in ["briefing", "daily summary", "morning summary", "store summary", "today's summary"]):
        return "daily_briefing"
    if any(w in q for w in ["create purchase order", "draft po", "create po", "propose po", "order from"]):
        return "propose_po"
    if any(w in q for w in ["adjust reorder", "update reorder", "change reorder"]):
        return "propose_reorder_adjust"
    if any(w in q for w in ["flag expiry", "flag expired", "quarantine batch", "flag batch"]):
        return "propose_flag_batch"
    if any(w in q for w in ["generate report", "export report", "csv report", "valuation report"]):
        return "propose_report"
    if any(w in q for w in ["forecast", "predict", "demand", "stockout", "confidence", "projection"]):
        return "demand_forecast"
    if any(w in q for w in ["reorder", "restock", "what to order", "what should i buy", "replenish"]):
        return "reorder_recommendation"
    if any(w in q for w in ["expire", "expiry", "fefo", "batch", "spoiled", "near expiry"]):
        return "expiry_status"
    if any(w in q for w in ["supplier", "pending po", "purchase order", "delivery", "lead time", "vendor"]):
        return "supplier_intelligence"
    if any(w in q for w in ["sales", "revenue", "top selling", "fastest", "popular", "slow", "margin", "return", "weekly", "monthly"]):
        return "sales_intelligence"
    if any(w in q for w in ["low stock", "out of stock", "excess", "overstock", "coverage", "movement", "unusual", "valuation", "inventory", "stock"]):
        return "inventory_intelligence"
    return "daily_briefing" if role == UserRole.MANAGER else "inventory_intelligence"


def _compose_inventory_markdown(data: Dict[str, Any], include_financials: bool) -> Dict[str, Any]:
    s = data["summary"]
    cur = data["store"]["currency"]
    lines = [
        f"### Inventory Intelligence — {data['store']['name']} (`{data['store']['code']}`)",
        "",
        f"- **Active SKUs:** {s['total_products']} | **Total On Hand:** {s['total_units_on_hand']:,} units",
        f"- **Out of Stock:** {s['out_of_stock_count']} | **Low Stock:** {s['low_stock_count']} | **Excess Inventory:** {s['excess_inventory_count']}",
    ]
    if include_financials and "total_valuation" in s:
        lines.append(f"- **Total Cost Valuation:** {cur} {s['total_valuation']:,.2f}")

    table = None
    critical = data["out_of_stock"] + data["low_stock"]
    if critical:
        lines.append("")
        lines.append("#### Out-of-Stock & Low-Stock SKUs (Historical / Live Stock)")
        lines.append("| SKU | Product | Available | Min Level | Coverage (Days) |")
        lines.append("|---|---|---:|---:|---:|")
        rows = []
        for item in critical[:8]:
            cov = f"{item['days_coverage']}d" if item["days_coverage"] is not None else "No 30d sales"
            lines.append(f"| `{item['sku']}` | {item['name']} | {item['available']} {item['unit']} | {item['min_stock_level']} | {cov} |")
            rows.append([item["sku"], item["name"], f"{item['available']} {item['unit']}", item["min_stock_level"], cov])
        table = {"title": "Stock Exceptions", "columns": ["SKU", "Product", "Available", "Min Level", "Coverage"], "rows": rows}

    if data["excess_inventory"]:
        lines.append("")
        lines.append(f"**Excess / Slow Coverage SKUs ({len(data['excess_inventory'])} shown):** " + ", ".join(
            f"{x['name']} ({x['available']} {x['unit']}, {x['days_coverage']}d cover)" if x["days_coverage"] else f"{x['name']} ({x['available']} {x['unit']})"
            for x in data["excess_inventory"][:4]
        ))

    if data["unusual_movements"]:
        lines.append("")
        lines.append("**Unusual Stock Movements (Last 14 Days):**")
        for m in data["unusual_movements"][:5]:
            lines.append(f"- `{m['sku']}` **{m['product']}**: `{m['type']}` ({m['quantity_delta']:+d} units) on {m['recorded_at']} — {m['notes']}")

    if s["skus_without_30d_sales_for_coverage"] > 0:
        lines.append("")
        lines.append(f"> *Data Limitation:* {s['skus_without_30d_sales_for_coverage']} stocked SKU(s) had zero paid sales in the past 30 days, so days-of-coverage could not be calculated.")

    chart = None
    if critical:
        chart = {
            "type": "bar",
            "title": "Critical Stock vs Minimum Safety Level",
            "xKey": "sku",
            "series": [
                {"key": "available", "label": "Available", "color": "#EF4444"},
                {"key": "min_level", "label": "Min Threshold", "color": "#64748B"},
            ],
            "data": [{"sku": i["sku"], "available": i["available"], "min_level": i["min_stock_level"]} for i in critical[:8]],
        }

    return {"markdown": "\n".join(lines), "tables": [table] if table else [], "charts": [chart] if chart else []}


def _compose_expiry_markdown(data: Dict[str, Any], include_financials: bool) -> Dict[str, Any]:
    s = data["summary"]
    cur = data["store"]["currency"]
    lines = [
        f"### Expiry & FEFO Intelligence — {data['store']['name']} (`{data['store']['code']}`)",
        "",
        f"- **Already Expired:** {s['expired_batches']} batch(es)" + (f" ({cur} {s.get('at_risk_value_expired', 0):,.2f} cost risk)" if include_financials else ""),
        f"- **Expiring in ≤ 7 Days:** {s['expiring_within_7d']} batch(es)" + (f" ({cur} {s.get('at_risk_value_7d', 0):,.2f})" if include_financials else ""),
        f"- **Expiring in 8–15 Days:** {s['expiring_8_to_15d']} batch(es)" + (f" ({cur} {s.get('at_risk_value_15d', 0):,.2f})" if include_financials else ""),
        f"- **Expiring in 16–30 Days:** {s['expiring_16_to_30d']} batch(es)" + (f" ({cur} {s.get('at_risk_value_30d', 0):,.2f})" if include_financials else ""),
    ]
    if include_financials:
        lines.append(f"- **Total At-Risk Cost Value (Expired + Next 30d):** **{cur} {s.get('total_30d_plus_expired_at_risk_value', 0):,.2f}**")

    urgent = data["expired"] + data["within_7_days"] + data["within_15_days"] + data["within_30_days"]
    tables = []
    if not urgent:
        lines.append("\nNo active stock batches are expired or expiring within the next 30 days.")
    else:
        lines.append("")
        lines.append("| Batch | Product | Expiry | Days Left | Qty | FEFO Action |")
        lines.append("|---|---|---|---:|---:|---|")
        rows = []
        for b in urgent[:10]:
            dstr = f"EXPIRED ({abs(b['days_remaining'])}d ago)" if b["days_remaining"] < 0 else f"{b['days_remaining']}d"
            lines.append(f"| `{b['batch_number']}` | {b['product_name']} | {b['expiry_date']} | {dstr} | {b['quantity']} {b['unit']} | {b['fefo_action']} |")
            rows.append([b["batch_number"], b["product_name"], b["expiry_date"], dstr, f"{b['quantity']} {b['unit']}", b["fefo_action"]])
        tables.append({"title": "FEFO Expiry Watchlist", "columns": ["Batch", "Product", "Expiry Date", "Days Left", "Qty", "FEFO Action"], "rows": rows})

    chart = None
    if include_financials and s.get("total_30d_plus_expired_at_risk_value", 0) > 0:
        chart = {
            "type": "bar",
            "title": f"Inventory Cost Value at Expiry Risk ({cur})",
            "xKey": "window",
            "series": [{"key": "value", "label": f"At-Risk Value ({cur})", "color": "#F59E0B"}],
            "data": [
                {"window": "Expired", "value": s.get("at_risk_value_expired", 0)},
                {"window": "0-7d", "value": s.get("at_risk_value_7d", 0)},
                {"window": "8-15d", "value": s.get("at_risk_value_15d", 0)},
                {"window": "16-30d", "value": s.get("at_risk_value_30d", 0)},
            ],
        }

    return {"markdown": "\n".join(lines), "tables": tables, "charts": [chart] if chart else []}


def _compose_demand_markdown(data: Dict[str, Any]) -> Dict[str, Any]:
    lines = [
        f"### Demand Forecast & Stockout Risk — {data['store']['name']}",
        f"> *Data Distinction:* **Historical 14d** figures are actual paid sales; **Next {data['horizon_days']}d** figures are **ML Predictions** from `DemandForecastingEngine`.",
        "",
    ]
    tables = []
    if data["forecasts"]:
        lines.append("| SKU | Product | 14d Actuals | 7d ML Forecast | Avail + Open PO | Confidence & Model |")
        lines.append("|---|---|---:|---:|---:|---|")
        rows = []
        for f in data["forecasts"]:
            net = f["available_stock"] + f["incoming_po"]
            conf_str = f"{int(f['confidence_score'] * 100)}% ({f['algorithm']})"
            lines.append(
                f"| `{f['sku']}` | {f['product_name']} | {f['historical_14d_actual_units']} | "
                f"**{f['predicted_demand_units']}** | {net} | {conf_str} |"
            )
            rows.append([f["sku"], f["product_name"], f["historical_14d_actual_units"], f["predicted_demand_units"], net, conf_str])
        tables.append({"title": f"Historical Actuals vs {data['horizon_days']}-Day ML Demand Forecast", "columns": ["SKU", "Product", "14d Actuals", "ML Forecast", "Net Supply", "Confidence"], "rows": rows})

        lines.append("")
        lines.append("**Model Notes & Limitations:**")
        for f in data["forecasts"][:3]:
            lines.append(f"- `{f['sku']}`: {f['limitation']}")

    if data["projected_stockout_risks"]:
        lines.append("")
        lines.append("#### Projected Stockout Alerts")
        for r in data["projected_stockout_risks"]:
            lines.append(
                f"- **{r['product_name']} (`{r['sku']}`):** Net stock ({r['available_plus_incoming']}) < predicted {data['horizon_days']}d demand ({r['predicted_demand']}) "
                f"— estimated shortfall of **{r['shortfall']} units** (~{r['estimated_days_before_stockout']}d coverage)."
            )

    charts = [data["chart"]] if data.get("chart") else []
    return {"markdown": "\n".join(lines), "tables": tables, "charts": charts}


def _compose_reorder_markdown(data: Dict[str, Any]) -> Dict[str, Any]:
    s = data["summary"]
    cur = data["store"]["currency"]
    lines = [
        f"### Reorder & Replenishment Intelligence — {data['store']['name']}",
        "",
        f"- **Actionable Reorders:** {s['actionable_reorders']} SKUs ({s['critical_count']} Critical) | **Estimated Procurement Cost:** {cur} {s['total_estimated_cost']:,.2f}",
        f"- **Deduplicated Open PO Coverage:** {s['deduplicated_with_pending_po']} SKU(s) already have pending/approved POs",
    ]
    tables = []
    if data["recommendations"]:
        lines.append("")
        lines.append("| SKU | Product | Avail / Open PO | ROP | Suggested Qty | Supplier | Est. Cost | Urgency |")
        lines.append("|---|---|---|---:|---:|---|---:|---|")
        rows = []
        for r in data["recommendations"]:
            lines.append(
                f"| `{r['sku']}` | {r['product_name']} | {r['available_stock']} / +{r['incoming_po_stock']} | {r['reorder_point']} | "
                f"**{r['recommended_quantity']}** | {r['supplier_name']} | {cur} {r['estimated_cost']:,.2f} | {r['urgency']} |"
            )
            rows.append([r["sku"], r["product_name"], f"{r['available_stock']} (+{r['incoming_po_stock']})", r["recommended_point"] if "recommended_point" in r else r["reorder_point"], r["recommended_quantity"], r["supplier_name"], f"{cur} {r['estimated_cost']:,.2f}", r["urgency"]])
        tables.append({"title": "Suggested Purchase Reorders", "columns": ["SKU", "Product", "Avail (+PO)", "ROP", "Order Qty", "Supplier", "Est. Cost", "Urgency"], "rows": rows})

        lines.append("")
        lines.append("**Why These Were Recommended:**")
        for r in data["recommendations"][:3]:
            lines.append(f"- `{r['sku']}`: {r['explanation']}")

    if data["covered_by_pending_pos"]:
        lines.append("")
        lines.append("**Pending Purchase Orders Prevented Duplicate Ordering:**")
        for c in data["covered_by_pending_pos"][:4]:
            lines.append(f"- `{c['sku']}` **{c['product_name']}**: {c['skip_reason']}")

    return {"markdown": "\n".join(lines), "tables": tables, "charts": []}


def _compose_sales_markdown(data: Dict[str, Any], include_profit: bool) -> Dict[str, Any]:
    p = data["periods"]
    cur = data["store"]["currency"]
    lines = [
        f"### Sales Intelligence — {data['store']['name']}",
        "",
        f"- **Today:** {p['today']['orders']} orders | {cur} {p['today']['revenue']:,.2f}" + (
            f" ({p['today']['vs_yesterday_pct']:+.1f}% vs yesterday)" if p["today"]["vs_yesterday_pct"] is not None else ""
        ),
        f"- **Last 7 Days:** {p['last_7d']['orders']} orders | {cur} {p['last_7d']['revenue']:,.2f}" + (
            f" ({p['last_7d']['vs_prior_7d_pct']:+.1f}% vs prior 7d)" if p["last_7d"]["vs_prior_7d_pct"] is not None else ""
        ),
        f"- **Last 30 Days:** {p['last_30d']['orders']} orders | {cur} {p['last_30d']['revenue']:,.2f}" + (
            f" • Margin: {p['last_30d'].get('margin_pct', 0)}% ({cur} {p['last_30d'].get('gross_profit', 0):,.2f} profit)" if include_profit else ""
        ),
        f"- **Returns (30d):** {p['returns_30d']['count']} return(s) ({cur} {p['returns_30d']['refund_total']:,.2f} refunded)",
    ]

    tables = []
    if data["top_products"]:
        lines.append("")
        lines.append("#### Top Performing Products (Last 30 Days)")
        rows = [[t["sku"], t["name"], t["units_30d"], f"{cur} {t['revenue_30d']:,.2f}"] for t in data["top_products"]]
        for r in rows:
            lines.append(f"- `{r[0]}` **{r[1]}**: {r[2]} units sold ({r[3]})")
        tables.append({"title": "Top 5 Revenue Performers (30d)", "columns": ["SKU", "Product", "Units Sold", "Revenue"], "rows": rows})

    if data["slow_moving_products"]:
        lines.append("")
        lines.append("**Slow-Moving Stocked Items (≤2 units sold in 30d):** " + ", ".join(
            f"{x['name']} (`{x['sku']}`, {x['available_stock']} on hand)" for x in data["slow_moving_products"]
        ))

    return {"markdown": "\n".join(lines), "tables": tables, "charts": [data["chart"]] if data.get("chart") else []}


def _compose_supplier_markdown(data: Dict[str, Any]) -> Dict[str, Any]:
    s = data["summary"]
    cur = data["store"]["currency"]
    lines = [
        f"### Supplier & Procurement Intelligence — {data['store']['name']}",
        "",
        f"- **Active Suppliers:** {s['total_suppliers']} | **Open POs:** {s['pending_pos_count']} ({s['overdue_pos_count']} overdue)",
        f"- **Goods Receipts Analyzed:** {s['goods_receipts_analyzed']} | **At-Risk SKUs Missing Supplier:** {s['at_risk_skus_without_supplier']}",
    ]
    tables = []
    if data["pending_purchase_orders"]:
        rows = [
            [po["po_number"], po["supplier_name"], po["status"].upper(), f"{cur} {po['total_amount']:,.2f}", f"{po['expected_delivery']} {'(OVERDUE)' if po['is_overdue'] else ''}"]
            for po in data["pending_purchase_orders"]
        ]
        tables.append({"title": "Open Purchase Orders", "columns": ["PO #", "Supplier", "Status", "Total", "Expected Delivery"], "rows": rows})
        lines.append("")
        lines.append("**Open POs:** " + "; ".join(f"`{r[0]}` ({r[1]}, {r[2]}, {r[3]})" for r in rows[:5]))

    if data["supplier_delivery_history"]:
        lines.append("")
        lines.append("**Supplier On-Time Delivery History:**")
        for d in data["supplier_delivery_history"]:
            rate = f"{d['on_time_rate_pct']}% on-time" if d["on_time_rate_pct"] is not None else "No expected date recorded"
            lines.append(f"- **{d['supplier_name']}**: {d['deliveries_recorded']} receipt(s) ({rate})")
    else:
        lines.append("\n> *Delivery History Note:* No goods receipts recorded yet to score historical supplier on-time delivery.")

    if data["unlinked_low_stock_risks"]:
        lines.append("")
        lines.append("**Supplier Risk — Low-Stock SKUs Without Linked Supplier:** " + ", ".join(
            f"`{u['sku']}` {u['name']} ({u['available']} left)" for u in data["unlinked_low_stock_risks"]
        ))

    return {"markdown": "\n".join(lines), "tables": tables, "charts": []}


def _compose_briefing_markdown(data: Dict[str, Any]) -> Dict[str, Any]:
    cur = data["store"]["currency"]
    c = data["critical_stock"]
    e = data["expiry_risk"]
    r = data["replenishment"]
    sh = data["sales_highlights"]
    ex = data["operational_exceptions"]

    lines = [
        f"### Daily AI Operations Briefing — {data['store']['name']} (`{data['store']['code']}`)",
        "",
        f"1. **Critical Stock Alerts:** **{c['out_of_stock_count']}** out of stock, **{c['low_stock_count']}** low stock (Inventory cost value: {cur} {c.get('total_valuation', 0):,.2f}).",
        f"2. **Near-Expiry Risk:** **{e['expired_batches']}** expired & **{e['expiring_within_7d']}** expiring within 7 days (Total 30d+expired at-risk cost: {cur} {e.get('total_30d_plus_expired_at_risk_value', 0):,.2f}).",
        f"3. **Replenishment Needed:** **{r['actionable_reorders']}** SKUs need reordering ({cur} {r['total_estimated_cost']:,.2f} est.); {r['deduplicated_with_pending_po']} covered by open POs.",
        f"4. **Sales Highlights:** Today **{sh['today']['orders']}** orders ({cur} {sh['today']['revenue']:,.2f}) • Last 7d **{cur} {sh['last_7d']['revenue']:,.2f}** ({sh['last_7d']['orders']} orders).",
        f"5. **Operational Exceptions:** {ex['overdue_pos']} overdue PO(s), {ex['unusual_stock_movements_14d']} unusual movement(s) in 14d, {ex['at_risk_skus_without_supplier']} low-stock SKU(s) missing a supplier link.",
    ]

    if data["top_sellers"]:
        lines.append("")
        lines.append("**Top Sellers (30d):** " + " • ".join(f"{t['name']} ({t['units_30d']} units, {cur} {t['revenue_30d']:,.2f})" for t in data["top_sellers"]))

    return {"markdown": "\n".join(lines), "tables": [], "charts": []}


def _compose_platform_markdown(data: Dict[str, Any]) -> Dict[str, Any]:
    ps = data["platform_summary"]
    apps = ps["onboarding_applications"]
    lines = [
        "### Platform-Wide Retail Intelligence (`PLATFORM_ADMIN`)",
        "",
        f"- **Registered Stores:** {ps['total_stores']} total ({ps['active_stores']} active)",
        f"- **30-Day Aggregated Revenue:** ${ps['total_30d_revenue_all_stores']:,.2f} across {ps['total_30d_orders_all_stores']} paid orders",
        f"- **Onboarding Queue:** Pending={apps.get('PENDING', 0)} • Under Review={apps.get('UNDER_REVIEW', 0)} • Info Req={apps.get('INFORMATION_REQUESTED', 0)} • Approved={apps.get('APPROVED', 0)} • Rejected={apps.get('REJECTED', 0)}",
    ]

    rows = [
        [
            s["code"],
            s["name"],
            s["health_flag"],
            s["products"],
            f"{s['out_of_stock']} out / {s['low_stock']} low",
            s["near_or_expired_batches"],
            f"${s['sales_30d_revenue']:,.2f} ({s['sales_30d_orders']})",
            f"{s['managers']}M / {s['staff']}S",
        ]
        for s in data["stores"]
    ]
    if rows:
        lines.append("")
        lines.append("| Code | Store Name | Health | SKUs | Stock Risk | Expiry ≤30d | 30d Revenue | Team |")
        lines.append("|---|---|---|---:|---|---:|---:|---|")
        for r in rows:
            lines.append(f"| `{r[0]}` | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {r[6]} | {r[7]} |")

    tables = [{
        "title": "Cross-Store Health & Operational Comparison",
        "columns": ["Code", "Store Name", "Health", "SKUs", "Stock Risk", "Expiry ≤30d", "30d Revenue", "Team"],
        "rows": rows,
    }]

    if data["pending_applications"]:
        lines.append("")
        lines.append("**Pending Onboarding Applications:** " + "; ".join(
            f"`{a['reference_code']}` {a['store_name']} ({a['owner']}, {a['status']})"
            for a in data["pending_applications"]
        ))

    if data.get("inspected_store_briefing"):
        brief = _compose_briefing_markdown(data["inspected_store_briefing"])
        lines.append("")
        lines.append("---")
        lines.append(brief["markdown"])

    charts = [data["chart"]] if data.get("chart") else []
    return {"markdown": "\n".join(lines), "tables": tables, "charts": charts}


class AIAssistantEngine:
    @staticmethod
    def answer_query(db: Session, store: Store, question: str) -> Dict[str, Any]:
        """Backward-compatible synchronous wrapper for Manager single-store query."""
        facts = tool_daily_briefing(db, store)
        composed = _compose_briefing_markdown(facts)
        q = question.lower()
        if any(w in q for w in ["low stock", "out of stock", "valuation", "excess"]):
            facts = tool_inventory_intelligence(db, store, include_financials=True)
            composed = _compose_inventory_markdown(facts, True)
            intent = "inventory_intelligence"
        elif any(w in q for w in ["expire", "expiry", "batch"]):
            facts = tool_expiry_intelligence(db, store, include_financials=True)
            composed = _compose_expiry_markdown(facts, True)
            intent = "expiry_status"
        elif any(w in q for w in ["reorder", "what should i buy"]):
            facts = tool_reorder_intelligence(db, store)
            composed = _compose_reorder_markdown(facts)
            intent = "reorder_recommendation"
        elif any(w in q for w in ["fastest", "top selling", "sales", "revenue"]):
            facts = tool_sales_intelligence(db, store, include_profit=True)
            composed = _compose_sales_markdown(facts, True)
            intent = "sales_intelligence"
        else:
            intent = "daily_briefing"

        return {
            "question": question,
            "answer": composed["markdown"],
            "intent": intent,
            "data_summary": facts.get("summary") or facts.get("critical_stock"),
            "suggested_actions": [{"label": "Open AI Assistant", "path": "/ai-assistant"}],
            "tables": composed["tables"],
            "charts": composed["charts"],
            "sources": facts.get("sources", []),
            "source_timestamp": facts.get("as_of"),
            "provider_meta": {"provider_used": "local", "model_used": "stocksense-grounded-v2", "fallback_used": False},
        }

    @staticmethod
    async def run_copilot_turn(
        db: Session,
        user: User,
        question: str,
        assigned_store: Optional[Store] = None,
        conversation_id: Optional[int] = None,
        target_store_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        role = user.role

        # 1. Enforce security & prompt-injection / RBAC guardrails BEFORE running tools
        violation = detect_security_violation(question, role, assigned_store)
        if violation:
            db.add(AuditLog(
                store_id=assigned_store.id if assigned_store else None,
                user_id=user.id,
                action="AI_SECURITY_GUARD_TRIGGERED",
                entity_type="AIAssistant",
                entity_id=violation["code"],
                details={"role": role.value, "question_preview": question[:160]},
            ))
            db.commit()
            return {
                "conversation_id": conversation_id,
                "question": question,
                "answer": violation["message"],
                "intent": violation["code"].lower(),
                "blocked": True,
                "data_summary": None,
                "tables": [],
                "charts": [],
                "sources": [],
                "source_timestamp": _utc_now().isoformat(),
                "provider_meta": get_provider_status(),
                "proposed_action": None,
                "suggested_actions": [],
            }

        # 2. Load or create persistent conversation owned strictly by this user + role + store
        conv = None
        if conversation_id is not None:
            conv = db.query(AIConversation).filter(
                AIConversation.id == conversation_id,
                AIConversation.user_id == user.id,
                AIConversation.role_scope == role.value,
            ).first()
            if not conv:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
            if role != UserRole.PLATFORM_ADMIN and assigned_store and conv.store_id != assigned_store.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Conversation belongs to another store.")
        else:
            conv = AIConversation(
                user_id=user.id,
                store_id=assigned_store.id if (role != UserRole.PLATFORM_ADMIN and assigned_store) else None,
                role_scope=role.value,
                title=question.strip()[:80],
                last_message_at=_utc_now(),
            )
            db.add(conv)
            db.flush()

        history = [
            {"sender": m.sender, "content": m.content}
            for m in db.query(AIMessage).filter(AIMessage.conversation_id == conv.id).order_by(AIMessage.id.asc()).all()
        ]

        # 3. Execute role-validated deterministic database intelligence tools
        intent = _classify_intent(question, role)
        proposed_action = None
        suggested_actions: List[Dict[str, str]] = []
        facts: Dict[str, Any] = {}
        composed: Dict[str, Any] = {"markdown": "", "tables": [], "charts": []}

        if role == UserRole.PLATFORM_ADMIN:
            facts = tool_platform_intelligence(db, question=question, target_store_id=target_store_id)
            composed = _compose_platform_markdown(facts)
            scope_label = "Global StockSense Platform (All Registered Stores)"
            suggested_actions = [
                {"label": "Inspect Registered Stores", "path": "/stores"},
                {"label": "Review Onboarding Queue", "path": "/applications"},
            ]
            if intent == "platform_report":
                proposed_action = _create_pending_action(
                    db=db,
                    user=user,
                    store=None,
                    conversation_id=conv.id,
                    action_type="generate_report",
                    title="Generate Platform Store & Onboarding Health Report",
                    summary=f"Compile global cross-store health snapshot across {facts['platform_summary']['total_stores']} registered stores.",
                    affected_records=[{"store": s["code"], "health": s["health_flag"], "revenue_30d": s["sales_30d_revenue"]} for s in facts["stores"][:5]],
                    payload={"report_scope": "platform_health"},
                )

        else:
            # STAFF or MANAGER locked to assigned_store
            is_manager = (role == UserRole.MANAGER)
            scope_label = f"{assigned_store.name} ({assigned_store.code})"

            if intent == "inventory_intelligence":
                facts = tool_inventory_intelligence(db, assigned_store, include_financials=is_manager)
                composed = _compose_inventory_markdown(facts, is_manager)
                suggested_actions = [{"label": "Open Inventory Ledger", "path": "/inventory"}]
            elif intent == "expiry_status":
                facts = tool_expiry_intelligence(db, assigned_store, include_financials=is_manager)
                composed = _compose_expiry_markdown(facts, is_manager)
                suggested_actions = [{"label": "Open Batches & FEFO", "path": "/batches"}]
                if is_manager and (facts["expired"] or facts["within_7_days"]):
                    target_b = (facts["expired"] + facts["within_7_days"])[0]
                    proposed_action = _create_pending_action(
                        db=db,
                        user=user,
                        store=assigned_store,
                        conversation_id=conv.id,
                        action_type="flag_expiry_batch",
                        title=f"Flag Batch {target_b['batch_number']} ({target_b['product_name']})",
                        summary=f"Mark batch `{target_b['batch_number']}` (expires {target_b['expiry_date']}, {target_b['quantity']} {target_b['unit']}) as QUARANTINED and log audit record.",
                        affected_records=[target_b],
                        payload={"batch_id": target_b["batch_id"], "batch_number": target_b["batch_number"]},
                    )
            elif intent == "demand_forecast" and is_manager:
                facts = tool_demand_intelligence(db, assigned_store, question=question)
                composed = _compose_demand_markdown(facts)
                suggested_actions = [{"label": "Open Demand Forecasting", "path": "/forecasting"}]
            elif intent == "reorder_recommendation" and is_manager:
                facts = tool_reorder_intelligence(db, assigned_store)
                composed = _compose_reorder_markdown(facts)
                suggested_actions = [{"label": "Open Purchase Orders", "path": "/purchases"}]
                # Propose PO for top urgent SKU with linked supplier
                po_candidates = [r for r in facts["recommendations"] if r.get("supplier_id") and r["recommended_quantity"] > 0]
                if po_candidates:
                    top_rec = po_candidates[0]
                    proposed_action = _create_pending_action(
                        db=db,
                        user=user,
                        store=assigned_store,
                        conversation_id=conv.id,
                        action_type="create_purchase_order",
                        title=f"Create Draft PO for {top_rec['product_name']} ({top_rec['recommended_quantity']} units)",
                        summary=f"Create a PENDING Purchase Order with {top_rec['supplier_name']} for {top_rec['recommended_quantity']} units of {top_rec['product_name']} (`{top_rec['sku']}`) at ~{assigned_store.currency} {top_rec['estimated_cost']:,.2f}.",
                        affected_records=[{
                            "product_id": top_rec["product_id"],
                            "sku": top_rec["sku"],
                            "product_name": top_rec["product_name"],
                            "supplier": top_rec["supplier_name"],
                            "quantity": top_rec["recommended_quantity"],
                            "estimated_cost": top_rec["estimated_cost"],
                        }],
                        payload={
                            "supplier_id": top_rec["supplier_id"],
                            "product_id": top_rec["product_id"],
                            "quantity_ordered": top_rec["recommended_quantity"],
                            "unit_cost": top_rec["unit_cost"],
                        },
                    )
            elif intent == "supplier_intelligence" and is_manager:
                facts = tool_supplier_intelligence(db, assigned_store)
                composed = _compose_supplier_markdown(facts)
                suggested_actions = [{"label": "View Suppliers", "path": "/suppliers"}, {"label": "Manage Purchase Orders", "path": "/purchases"}]
            elif intent == "sales_intelligence":
                facts = tool_sales_intelligence(db, assigned_store, include_profit=is_manager)
                composed = _compose_sales_markdown(facts, is_manager)
                suggested_actions = [{"label": "View Sales History", "path": "/sales"}]
            elif intent == "propose_po" and is_manager:
                facts = tool_reorder_intelligence(db, assigned_store)
                composed = _compose_reorder_markdown(facts)
                po_candidates = [r for r in facts["recommendations"] if r.get("supplier_id") and r["recommended_quantity"] > 0]
                if po_candidates:
                    top_rec = po_candidates[0]
                    proposed_action = _create_pending_action(
                        db=db,
                        user=user,
                        store=assigned_store,
                        conversation_id=conv.id,
                        action_type="create_purchase_order",
                        title=f"Create Purchase Order: {top_rec['product_name']} ({top_rec['recommended_quantity']} units)",
                        summary=f"Proposed PO with **{top_rec['supplier_name']}** for **{top_rec['recommended_quantity']} units** of `{top_rec['sku']}` (**{top_rec['product_name']}**), estimated cost **{assigned_store.currency} {top_rec['estimated_cost']:,.2f}**.",
                        affected_records=[top_rec],
                        payload={
                            "supplier_id": top_rec["supplier_id"],
                            "product_id": top_rec["product_id"],
                            "quantity_ordered": top_rec["recommended_quantity"],
                            "unit_cost": top_rec["unit_cost"],
                        },
                    )
                else:
                    composed["markdown"] += "\n\n> No urgent SKUs with a linked supplier require a new PO right now."
            elif intent == "propose_reorder_adjust" and is_manager:
                facts = tool_reorder_intelligence(db, assigned_store)
                composed = _compose_reorder_markdown(facts)
                if facts["recommendations"]:
                    top_rec = facts["recommendations"][0]
                    new_rop_qty = max(10, int(top_rec["recommended_quantity"]))
                    proposed_action = _create_pending_action(
                        db=db,
                        user=user,
                        store=assigned_store,
                        conversation_id=conv.id,
                        action_type="adjust_reorder_quantity",
                        title=f"Adjust Reorder Qty for {top_rec['product_name']} -> {new_rop_qty} units",
                        summary=f"Update default reorder quantity on `{top_rec['sku']}` to **{new_rop_qty} units** based on current demand & {top_rec['lead_time_days']}d supplier lead time.",
                        affected_records=[{"product_id": top_rec["product_id"], "sku": top_rec["sku"], "proposed_reorder_quantity": new_rop_qty}],
                        payload={"product_id": top_rec["product_id"], "reorder_quantity": new_rop_qty},
                    )
            elif intent == "propose_flag_batch" and is_manager:
                facts = tool_expiry_intelligence(db, assigned_store, include_financials=True)
                composed = _compose_expiry_markdown(facts, True)
                target_list = facts["expired"] + facts["within_7_days"]
                if target_list:
                    tb = target_list[0]
                    proposed_action = _create_pending_action(
                        db=db,
                        user=user,
                        store=assigned_store,
                        conversation_id=conv.id,
                        action_type="flag_expiry_batch",
                        title=f"Flag Expiry Batch {tb['batch_number']}",
                        summary=f"Flag batch `{tb['batch_number']}` ({tb['product_name']}, expires {tb['expiry_date']}, qty {tb['quantity']}) as QUARANTINED.",
                        affected_records=[tb],
                        payload={"batch_id": tb["batch_id"], "batch_number": tb["batch_number"]},
                    )
                else:
                    composed["markdown"] += "\n\n> No expired or ≤7d expiring batches found to flag."
            elif intent == "propose_report" and is_manager:
                facts = tool_daily_briefing(db, assigned_store)
                composed = _compose_briefing_markdown(facts)
                proposed_action = _create_pending_action(
                    db=db,
                    user=user,
                    store=assigned_store,
                    conversation_id=conv.id,
                    action_type="generate_report",
                    title=f"Generate Store Valuation & Operations Report ({assigned_store.code})",
                    summary=f"Compile real CSV & summary snapshot for **{assigned_store.name}** from live inventory & sales records.",
                    affected_records=[{"store_id": assigned_store.id, "store_code": assigned_store.code, "report_type": "inventory_valuation"}],
                    payload={"report_scope": "inventory_valuation"},
                )
            else:
                # Daily Briefing (Manager) or Inventory Overview (Staff)
                if is_manager:
                    facts = tool_daily_briefing(db, assigned_store)
                    composed = _compose_briefing_markdown(facts)
                    suggested_actions = [
                        {"label": "Low Stock Check", "query": "Which products are low or out of stock?"},
                        {"label": "7-Day Demand Forecast", "query": "Forecast demand and stockout risk for next 7 days"},
                        {"label": "What to Reorder?", "query": "What should I reorder today avoiding duplicates?"},
                    ]
                else:
                    facts = tool_inventory_intelligence(db, assigned_store, include_financials=False)
                    composed = _compose_inventory_markdown(facts, False)
                    suggested_actions = [
                        {"label": "Expiring Batches (FEFO)", "query": "Show batches expiring within 7, 15, and 30 days"},
                        {"label": "Top Selling Today", "query": "Show today's sales and top selling items"},
                    ]

        # 4. Optional async LLM synthesis grounded strictly on verified JSON facts
        llm_res = await synthesize_grounded_response(
            question=question,
            role_scope=role.value,
            scope_label=scope_label,
            structured_facts=facts,
            deterministic_markdown=composed["markdown"],
            conversation_history=history,
        )

        # 5. Persist messages cleanly in conversation history
        now = _utc_now()
        user_msg = AIMessage(conversation_id=conv.id, sender="user", content=question, intent=intent)
        assistant_payload = {
            "tables": composed["tables"],
            "charts": composed["charts"],
            "sources": facts.get("sources", []),
            "source_timestamp": facts.get("as_of"),
            "provider_meta": {
                "provider_used": llm_res["provider_used"],
                "model_used": llm_res["model_used"],
                "fallback_used": llm_res["fallback_used"],
                "provider_notice": llm_res["provider_notice"],
            },
            "proposed_action": proposed_action,
            "suggested_actions": suggested_actions,
        }
        bot_msg = AIMessage(
            conversation_id=conv.id,
            sender="assistant",
            content=llm_res["answer"],
            intent=intent,
            structured_payload=assistant_payload,
        )
        conv.last_message_at = now
        db.add(user_msg)
        db.add(bot_msg)
        db.commit()

        return {
            "conversation_id": conv.id,
            "question": question,
            "answer": llm_res["answer"],
            "intent": intent,
            "blocked": False,
            "data_summary": facts.get("summary") or facts.get("platform_summary") or facts.get("critical_stock"),
            "tables": composed["tables"],
            "charts": composed["charts"],
            "sources": facts.get("sources", []),
            "source_timestamp": facts.get("as_of"),
            "provider_meta": assistant_payload["provider_meta"],
            "proposed_action": proposed_action,
            "suggested_actions": suggested_actions,
        }

    @staticmethod
    def confirm_pending_action(db: Session, action_token: str, current_user: User) -> Dict[str, Any]:
        action = db.query(AIPendingAction).filter(AIPendingAction.action_token == action_token).first()
        if not action:
            raise HTTPException(status_code=404, detail="Proposed action not found.")
        if action.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Only the requesting authorized user can confirm this proposed action.")
        if action.status != "pending":
            raise HTTPException(status_code=400, detail=f"Action is already '{action.status}' and cannot be re-executed.")

        exp = action.expires_at if action.expires_at.tzinfo else action.expires_at.replace(tzinfo=timezone.utc)
        if exp <= _utc_now():
            action.status = "expired"
            db.commit()
            raise HTTPException(status_code=400, detail="Proposed action has expired. Ask the AI Copilot to generate a fresh proposal.")

        # Re-validate RBAC and store authorization on backend BEFORE executing any state mutation
        role = current_user.role
        if role == UserRole.STAFF:
            raise HTTPException(status_code=403, detail="Staff accounts are read-only and cannot execute AI operational mutations.")

        store = None
        if action.store_id is not None:
            if role != UserRole.MANAGER:
                raise HTTPException(status_code=403, detail="Only an authorized Store Manager may execute store-level operational actions.")
            membership = db.query(StoreMembership).filter(
                StoreMembership.user_id == current_user.id,
                StoreMembership.store_id == action.store_id,
            ).first()
            if not membership:
                raise HTTPException(status_code=403, detail="Store membership authorization failed for this action.")
            store = db.query(Store).filter(Store.id == action.store_id, Store.is_active == True).first()
            if not store:
                raise HTTPException(status_code=403, detail="Target store is inactive or inaccessible.")

        payload = action.payload or {}
        result: Dict[str, Any] = {}

        if action.action_type == "create_purchase_order":
            po_in = PurchaseOrderCreate(
                supplier_id=int(payload["supplier_id"]),
                expected_delivery_date=date.today() + timedelta(days=7),
                notes=f"Created via StockSense AI Copilot (Action {action.action_token})",
                items=[
                    PurchaseOrderItemCreate(
                        product_id=int(payload["product_id"]),
                        quantity_ordered=int(payload["quantity_ordered"]),
                        unit_cost=float(payload.get("unit_cost", 0.0)),
                        tax_rate=0.0,
                    )
                ],
            )
            po = PurchaseService.create_purchase_order(db, store, po_in, user_id=current_user.id)
            result = {
                "po_id": po.id,
                "po_number": po.po_number,
                "status": po.status.value,
                "total_amount": float(po.total_amount),
                "message": f"Created Purchase Order {po.po_number} successfully.",
            }
            backend_cache.invalidate_store(store.id)

        elif action.action_type == "adjust_reorder_quantity":
            prod = db.query(Product).filter(Product.id == int(payload["product_id"]), Product.store_id == store.id).first()
            if not prod:
                raise HTTPException(status_code=404, detail="Target product not found in authorized store.")
            old_qty = prod.reorder_quantity
            prod.reorder_quantity = int(payload["reorder_quantity"])
            db.flush()
            result = {
                "product_id": prod.id,
                "sku": prod.sku,
                "old_reorder_quantity": old_qty,
                "new_reorder_quantity": prod.reorder_quantity,
                "message": f"Updated reorder quantity for {prod.sku} from {old_qty} to {prod.reorder_quantity}.",
            }
            backend_cache.invalidate_store(store.id)

        elif action.action_type == "flag_expiry_batch":
            batch = db.query(StockBatch).filter(StockBatch.id == int(payload["batch_id"]), StockBatch.store_id == store.id).first()
            if not batch:
                raise HTTPException(status_code=404, detail="Target batch not found in authorized store.")
            prev_status = batch.status.value if hasattr(batch.status, "value") else str(batch.status)
            batch.status = BatchStatus.QUARANTINED
            db.flush()
            result = {
                "batch_id": batch.id,
                "batch_number": batch.batch_number,
                "previous_status": prev_status,
                "new_status": batch.status.value,
                "message": f"Flagged batch {batch.batch_number} as QUARANTINED.",
            }
            backend_cache.invalidate_store(store.id)

        elif action.action_type == "generate_report":
            if role == UserRole.PLATFORM_ADMIN:
                platform_data = tool_platform_intelligence(db)
                result = {
                    "report_scope": "platform_health",
                    "stores_covered": platform_data["platform_summary"]["total_stores"],
                    "generated_at": _utc_now().isoformat(),
                    "message": f"Generated verified platform health report covering {platform_data['platform_summary']['total_stores']} registered stores.",
                }
            else:
                csv_content = AnalyticsService.generate_csv_report(db, store, report_type="inventory_valuation")
                line_count = max(0, len(csv_content.strip().splitlines()) - 1)
                result = {
                    "report_scope": "inventory_valuation",
                    "row_count": line_count,
                    "csv_preview": "\n".join(csv_content.strip().splitlines()[:8]),
                    "generated_at": _utc_now().isoformat(),
                    "message": f"Generated inventory valuation CSV report with {line_count} product row(s).",
                }
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported AI action type '{action.action_type}'.")

        action.status = "confirmed"
        action.execution_result = result
        action.executed_at = _utc_now()

        db.add(AuditLog(
            store_id=store.id if store else None,
            user_id=current_user.id,
            action="AI_ACTION_EXECUTED",
            entity_type="AIPendingAction",
            entity_id=action.action_token,
            details={"action_type": action.action_type, "result": result},
        ))
        db.commit()
        return {
            "action_token": action.action_token,
            "action_type": action.action_type,
            "status": action.status,
            "result": result,
            "executed_at": action.executed_at.isoformat(),
        }

    @staticmethod
    def cancel_pending_action(db: Session, action_token: str, current_user: User) -> Dict[str, Any]:
        action = db.query(AIPendingAction).filter(AIPendingAction.action_token == action_token).first()
        if not action:
            raise HTTPException(status_code=404, detail="Proposed action not found.")
        if action.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Unauthorized to cancel this action.")
        if action.status == "pending":
            action.status = "cancelled"
            db.add(AuditLog(
                store_id=action.store_id,
                user_id=current_user.id,
                action="AI_ACTION_CANCELLED",
                entity_type="AIPendingAction",
                entity_id=action.action_token,
                details={"action_type": action.action_type},
            ))
            db.commit()
        return {"action_token": action.action_token, "status": action.status}

from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class DashboardMetricsResponse(BaseModel):
    total_products: int
    total_stock_quantity: int
    total_inventory_valuation: float
    total_sales_count: int
    total_revenue: float
    today_revenue: float
    estimated_gross_profit: float
    low_stock_count: int
    out_of_stock_count: int
    expiring_soon_count: int
    expired_batches_count: int
    pending_po_count: int


class SalesOverviewPoint(BaseModel):
    date: str
    revenue: float
    orders_count: int
    profit: float


class CategorySalesPoint(BaseModel):
    category_name: str
    sales_value: float
    percentage: float


class TopProductPoint(BaseModel):
    product_id: int
    product_name: str
    sku: str
    units_sold: int
    revenue: float


class StockMovementTrendPoint(BaseModel):
    date: str
    stock_in: int
    stock_out: int

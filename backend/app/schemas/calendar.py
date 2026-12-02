from typing import List, Optional
from datetime import date, datetime
from pydantic import BaseModel, Field


class CalendarDaySummary(BaseModel):
    date: str
    day_number: int
    day_of_week: str
    is_today: bool = False
    opening_stock: int = 0
    received: int = 0
    sold: int = 0
    expired: int = 0
    adjustments: int = 0
    closing_stock: int = 0
    stock_value: Optional[float] = None
    status: str = "no_activity"  # healthy, warning, critical, no_activity
    status_reasons: List[str] = Field(default_factory=list)
    activity_count: int = 0
    reconciliation_valid: bool = True
    is_incomplete: bool = False


class MonthlyActivityResponse(BaseModel):
    year: int
    month: int
    store_id: int
    store_name: str
    total_opening_stock: int = 0
    total_closing_stock: int = 0
    total_received: int = 0
    total_sold: int = 0
    total_expired: int = 0
    total_adjustments: int = 0
    net_change: int = 0
    days: List[CalendarDaySummary]


class SalesActivityItem(BaseModel):
    sale_id: int
    invoice_number: str
    customer_name: Optional[str] = "Walk-in Customer"
    product_id: int
    product_name: str
    sku: str
    quantity: int
    unit_price: float
    total_price: float
    time_str: str
    created_at: datetime


class ReceivingActivityItem(BaseModel):
    goods_receipt_id: Optional[int] = None
    receipt_number: Optional[str] = None
    po_number: Optional[str] = None
    supplier_name: Optional[str] = "Standard Supplier"
    product_id: int
    product_name: str
    sku: str
    quantity: int
    batch_number: Optional[str] = None
    expiry_date: Optional[date] = None
    unit_cost: float
    time_str: str
    created_at: datetime


class ExpiryActivityItem(BaseModel):
    batch_id: Optional[int] = None
    batch_number: Optional[str] = None
    product_id: int
    product_name: str
    sku: str
    quantity: int
    expiry_date: Optional[date] = None
    unit_cost: float
    reason: str
    time_str: str
    created_at: datetime


class MovementActivityItem(BaseModel):
    movement_id: int
    movement_type: str
    product_id: int
    product_name: str
    sku: str
    quantity: int
    previous_quantity: int
    new_quantity: int
    unit_cost: float
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    notes: Optional[str] = None
    performed_by: Optional[str] = None
    time_str: str
    created_at: datetime


class DailyActivityDetailResponse(BaseModel):
    date: str
    store_id: int
    store_name: str
    opening_stock: int
    received: int
    sold: int
    expired: int
    adjustments: int
    closing_stock: int
    stock_value: Optional[float] = None
    status: str
    status_reasons: List[str] = Field(default_factory=list)
    reconciliation_formula: str
    reconciliation_verified: bool = True
    sales: List[SalesActivityItem] = Field(default_factory=list)
    receiving: List[ReceivingActivityItem] = Field(default_factory=list)
    expiries: List[ExpiryActivityItem] = Field(default_factory=list)
    movements: List[MovementActivityItem] = Field(default_factory=list)

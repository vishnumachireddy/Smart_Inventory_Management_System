from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.inventory import BatchStatus, MovementType


class StockBatchBase(BaseModel):
    product_id: int
    batch_number: str
    manufacturing_date: Optional[date] = None
    expiry_date: date
    received_quantity: int = Field(..., gt=0)
    purchase_cost: float = Field(0.0, ge=0)
    status: BatchStatus = BatchStatus.ACTIVE


class StockBatchCreate(StockBatchBase):
    pass


class StockBatchResponse(StockBatchBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    current_quantity: int
    product_name: Optional[str] = None
    product_sku: Optional[str] = None
    days_until_expiry: Optional[int] = None
    is_expired: bool = False
    created_at: datetime


class StockAdjustmentCreate(BaseModel):
    product_id: int
    batch_id: Optional[int] = None
    adjustment_type: MovementType = Field(..., description="adjustment, damage, return, etc.")
    quantity: int = Field(..., description="Quantity delta: positive to increase, negative to decrease")
    unit_cost: Optional[float] = 0.0
    reason: str = Field(..., min_length=3)
    notes: Optional[str] = None


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    product_id: int
    product_name: Optional[str] = None
    product_sku: Optional[str] = None
    batch_id: Optional[int] = None
    batch_number: Optional[str] = None
    movement_type: MovementType
    quantity: int
    previous_quantity: int
    new_quantity: int
    unit_cost: float
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    notes: Optional[str] = None
    performed_by_name: Optional[str] = None
    created_at: datetime


class InventorySummaryResponse(BaseModel):
    product_id: int
    product_name: str
    sku: str
    category_name: str
    unit: str
    quantity_on_hand: int
    quantity_reserved: int
    quantity_damaged: int
    quantity_available: int
    min_stock_level: int
    reorder_quantity: int
    stock_status: str  # in_stock, low_stock, out_of_stock
    total_batches: int
    nearest_expiry_date: Optional[date] = None
    inventory_valuation: float

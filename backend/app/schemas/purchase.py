from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.purchase import PurchaseOrderStatus


class PurchaseOrderItemCreate(BaseModel):
    product_id: int
    quantity_ordered: int = Field(..., gt=0)
    unit_cost: float = Field(..., ge=0)
    tax_rate: float = Field(0.0, ge=0)


class PurchaseOrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_order_id: int
    product_id: int
    product_name: Optional[str] = None
    product_sku: Optional[str] = None
    quantity_ordered: int
    quantity_received: int
    unit_cost: float
    tax_rate: float
    total_cost: float


class PurchaseOrderCreate(BaseModel):
    supplier_id: int
    expected_delivery_date: Optional[date] = None
    notes: Optional[str] = None
    items: List[PurchaseOrderItemCreate] = Field(..., min_length=1)


class GoodsReceiptItemCreate(BaseModel):
    purchase_order_item_id: Optional[int] = None
    product_id: int
    quantity_received: int = Field(..., gt=0)
    batch_number: str = Field(..., min_length=1)
    manufacturing_date: Optional[date] = None
    expiry_date: date
    unit_cost: float = Field(0.0, ge=0)


class GoodsReceiptCreate(BaseModel):
    purchase_order_id: int
    notes: Optional[str] = None
    items: List[GoodsReceiptItemCreate] = Field(..., min_length=1)


class GoodsReceiptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    purchase_order_id: int
    receipt_number: str
    received_date: date
    notes: Optional[str] = None
    received_by_name: Optional[str] = None
    created_at: datetime


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    po_number: str
    supplier_id: int
    supplier_name: Optional[str] = None
    status: PurchaseOrderStatus
    subtotal: float
    tax_amount: float
    total_amount: float
    expected_delivery_date: Optional[date] = None
    notes: Optional[str] = None
    created_by_name: Optional[str] = None
    items: List[PurchaseOrderItemResponse] = []
    created_at: datetime

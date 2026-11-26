from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.sales import PaymentMethod, PaymentStatus


class CartItemSchema(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0)
    unit_price: Optional[float] = None
    discount: float = Field(0.0, ge=0)


class CheckoutRequest(BaseModel):
    customer_name: Optional[str] = "Walk-in Customer"
    customer_phone: Optional[str] = None
    payment_method: PaymentMethod = PaymentMethod.CASH
    notes: Optional[str] = None
    items: List[CartItemSchema] = Field(..., min_length=1)


class SaleBatchAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    batch_number: Optional[str] = None
    quantity: int
    unit_cost: float


class SaleItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: Optional[str] = None
    product_sku: Optional[str] = None
    quantity: int
    unit_price: float
    discount: float
    tax_amount: float
    total_price: float
    cost_price: float
    batch_allocations: List[SaleBatchAllocationResponse] = []


class SaleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    invoice_number: str
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    subtotal: float
    discount_amount: float
    tax_amount: float
    total_amount: float
    total_cost_amount: float
    gross_profit: Optional[float] = 0.0
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    cashier_name: Optional[str] = None
    notes: Optional[str] = None
    items: List[SaleItemResponse] = []
    created_at: datetime


class SaleReturnRequest(BaseModel):
    sale_id: int
    return_reason: str = Field(..., min_length=3)
    refund_amount: float = Field(..., gt=0)
    items_to_restock: Optional[List[dict]] = None  # [{"product_id": 1, "quantity": 1, "batch_id": 2}]
    notes: Optional[str] = None


class SaleReturnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    sale_id: int
    return_number: str
    return_reason: str
    refund_amount: float
    processed_by_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

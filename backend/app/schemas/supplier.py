from typing import Optional, List, Any
from datetime import datetime, date
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.models.supplier import SupplierStatus


class SupplierBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    contact_person: str = Field(..., min_length=1, max_length=150)
    phone: str = Field(..., min_length=1, max_length=50)
    email: Optional[EmailStr] = None
    alternate_phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    tax_id: Optional[str] = None
    website: Optional[str] = None
    notes: Optional[str] = None
    status: SupplierStatus = SupplierStatus.ACTIVE


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    alternate_phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    tax_id: Optional[str] = None
    website: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[SupplierStatus] = None


class SupplierProductCreate(BaseModel):
    supplier_id: Optional[int] = None
    product_id: Optional[int] = None
    new_product_name: Optional[str] = None
    new_product_category_id: Optional[int] = None
    new_product_sku: Optional[str] = None
    new_product_selling_price: Optional[float] = None
    supplier_product_code: Optional[str] = None
    supplier_sku: Optional[str] = None
    purchase_price: float = Field(0.0, ge=0)
    last_purchase_price: Optional[float] = None
    lead_time_days: int = Field(7, ge=1)
    minimum_order_quantity: int = Field(1, ge=1)
    is_preferred: bool = False
    notes: Optional[str] = None


class SupplierProductUpdate(BaseModel):
    supplier_product_code: Optional[str] = None
    supplier_sku: Optional[str] = None
    purchase_price: Optional[float] = Field(None, ge=0)
    lead_time_days: Optional[int] = Field(None, ge=1)
    minimum_order_quantity: Optional[int] = Field(None, ge=1)
    is_preferred: Optional[bool] = None
    notes: Optional[str] = None


class SupplierProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    supplier_id: int
    product_id: int
    supplier_name: Optional[str] = None
    product_name: Optional[str] = None
    product_sku: Optional[str] = None
    category_name: Optional[str] = None
    unit: Optional[str] = None
    supplier_product_code: Optional[str] = None
    supplier_sku: Optional[str] = None
    purchase_price: float
    last_purchase_price: float
    lead_time_days: int
    minimum_order_quantity: int
    is_preferred: bool
    notes: Optional[str] = None
    created_at: datetime


class SupplierResponse(SupplierBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    total_orders_count: int = 0
    total_purchased_value: float = 0.0
    products_supplied_count: int = 0
    pending_orders_count: int = 0
    last_purchase_date: Optional[date] = None
    created_at: datetime


class SupplierDetailResponse(SupplierResponse):
    products: List[SupplierProductResponse] = []
    recent_orders: List[dict] = []

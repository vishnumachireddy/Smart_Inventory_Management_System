from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.models.supplier import SupplierStatus


class SupplierBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    tax_id: Optional[str] = None
    status: SupplierStatus = SupplierStatus.ACTIVE


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    tax_id: Optional[str] = None
    status: Optional[SupplierStatus] = None


class SupplierProductCreate(BaseModel):
    product_id: int
    supplier_sku: Optional[str] = None
    lead_time_days: int = Field(7, ge=1)
    last_purchase_price: float = Field(0.0, ge=0)


class SupplierProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    product_id: int
    product_name: Optional[str] = None
    product_sku: Optional[str] = None
    supplier_sku: Optional[str] = None
    lead_time_days: int
    last_purchase_price: float
    created_at: datetime


class SupplierResponse(SupplierBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    total_orders_count: int = 0
    total_purchased_value: float = 0.0
    products_supplied_count: int = 0
    created_at: datetime

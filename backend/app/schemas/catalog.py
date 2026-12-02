from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.catalog import ProductStatus


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    slug: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class CategoryResponse(CategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    product_count: Optional[int] = 0
    total_sales_value: Optional[float] = 0.0
    created_at: datetime


class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    category_id: int
    sku: str = Field(..., min_length=1, max_length=100)
    barcode: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    unit: str = "pcs"
    purchase_price: float = Field(0.0, ge=0)
    selling_price: float = Field(0.0, ge=0)
    tax_percentage: float = Field(0.0, ge=0, le=100)
    min_stock_level: int = Field(10, ge=0)
    reorder_quantity: int = Field(50, ge=1)
    image_url: Optional[str] = None
    status: ProductStatus = ProductStatus.ACTIVE


class ProductCreate(ProductBase):
    initial_stock: Optional[int] = Field(0, ge=0)
    initial_batch_number: Optional[str] = None
    initial_expiry_date: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category_id: Optional[int] = None
    barcode: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    unit: Optional[str] = None
    purchase_price: Optional[float] = Field(None, ge=0)
    selling_price: Optional[float] = Field(None, ge=0)
    tax_percentage: Optional[float] = Field(None, ge=0, le=100)
    min_stock_level: Optional[int] = Field(None, ge=0)
    reorder_quantity: Optional[int] = Field(None, ge=1)
    image_url: Optional[str] = None
    status: Optional[ProductStatus] = None


class ProductResponse(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    category_name: Optional[str] = None
    quantity_on_hand: int = 0
    quantity_reserved: int = 0
    quantity_damaged: int = 0
    quantity_available: int = 0
    inventory_value: float = 0.0
    preferred_supplier_name: Optional[str] = None
    suppliers_count: int = 0
    additional_suppliers_count: int = 0
    created_at: datetime

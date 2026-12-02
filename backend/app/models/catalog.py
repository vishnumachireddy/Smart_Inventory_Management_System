import enum
from typing import Optional, List
from sqlalchemy import String, Boolean, Numeric, ForeignKey, Enum as SQLEnum, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, TimestampMixin


class ProductStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DISCONTINUED = "discontinued"


class Category(Base, TimestampMixin):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("store_id", "slug", name="uq_category_store_slug"),
    )

    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    products: Mapped[List["Product"]] = relationship("Product", back_populates="category")


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("store_id", "sku", name="uq_product_store_sku"),
    )

    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    barcode: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    brand: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    unit: Mapped[str] = mapped_column(String(50), default="pcs", nullable=False)  # pcs, kg, box, litre, etc.
    purchase_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    selling_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    tax_percentage: Mapped[float] = mapped_column(Numeric(5, 2), default=0.00, nullable=False)
    min_stock_level: Mapped[int] = mapped_column(default=10, nullable=False)
    reorder_quantity: Mapped[int] = mapped_column(default=50, nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[ProductStatus] = mapped_column(SQLEnum(ProductStatus), default=ProductStatus.ACTIVE, nullable=False)

    category: Mapped["Category"] = relationship("Category", back_populates="products")
    inventory: Mapped[Optional["Inventory"]] = relationship("Inventory", back_populates="product", uselist=False, cascade="all, delete-orphan")
    batches: Mapped[List["StockBatch"]] = relationship("StockBatch", back_populates="product", cascade="all, delete-orphan")
    supplier_products: Mapped[List["app.models.supplier.SupplierProduct"]] = relationship(
        "app.models.supplier.SupplierProduct", back_populates="product", cascade="all, delete-orphan"
    )

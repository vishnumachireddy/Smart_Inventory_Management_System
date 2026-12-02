import os
os.environ["SQLALCHEMY_NO_CYTHON"] = "1"

import random
import secrets
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import func
from app.core.config import settings
from app.database.connection import SessionLocal
from app.core.security import get_password_hash, verify_password
from app.models.auth import User, Store, StoreMembership, UserRole
from app.models.catalog import Category, Product, ProductStatus
from app.models.supplier import Supplier, SupplierProduct, SupplierStatus
from app.models.inventory import Inventory, StockBatch, StockMovement, BatchStatus, MovementType
from app.models.purchase import PurchaseOrder, PurchaseOrderItem, GoodsReceipt, GoodsReceiptItem, PurchaseOrderStatus
from app.models.sales import Sale, SaleItem, SaleBatchAllocation, PaymentMethod, PaymentStatus
from app.services.notification_service import NotificationService


def _is_truthy(val: str) -> bool:
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_seed_password(env_var: str, dev_default: str) -> str:
    """Return explicit env password, dev default in non-prod, or high-entropy random secret in production."""
    configured = os.environ.get(env_var, "").strip()
    if configured:
        return configured
    if settings.APP_ENV.strip().lower() == "production":
        return secrets.token_urlsafe(24)
    return dev_default


def _sync_seeded_password(user: User, env_var: str, dev_default: str) -> None:
    """Rotate weak demo passwords in production or when rotation is explicitly requested."""
    is_prod = settings.APP_ENV.strip().lower() == "production"
    rotate_all = _is_truthy(os.environ.get("ROTATE_SEEDED_PASSWORDS", ""))
    override = os.environ.get(env_var, "").strip()
    if not (is_prod or rotate_all or override):
        return

    has_weak_demo_pwd = verify_password(dev_default, user.hashed_password)
    if has_weak_demo_pwd or rotate_all or (override and not verify_password(override, user.hashed_password)):
        new_password = override or (secrets.token_urlsafe(24) if (is_prod or rotate_all) else dev_default)
        user.hashed_password = get_password_hash(new_password)
        print(f"Rotated seeded credentials for account: {user.username}")


def seed_database():
    db = SessionLocal()
    try:
        print("Starting StockSense database seeding...")

        # 1. Create Default Store
        store = db.query(Store).filter(Store.code == "STR-001").first()
        if not store:
            store = Store(
                name="StockSense Central Supermarket",
                code="STR-001",
                address="742 Evergreen Terrace, Retail District, Suite 100",
                phone="+1 (555) 234-5678",
                email="store@stocksense.retail",
                currency="USD",
                tax_rate=0.08,
                is_active=True
            )
            db.add(store)
            db.flush()
            print("Created Default Store: StockSense Central Supermarket")

        # 2. Users (Strictly 3 roles: PLATFORM_ADMIN, MANAGER, STAFF)
        platform_email = os.environ.get("SEED_PLATFORM_ADMIN_EMAIL", "smartadmin4@gmail.com").strip().lower()
        p_admin = (
            db.query(User)
            .filter((func.lower(User.email) == platform_email) | (User.username == "platform_admin"))
            .first()
        )
        if not p_admin:
            p_admin = User(
                email=platform_email,
                username="platform_admin",
                hashed_password=get_password_hash(_resolve_seed_password("SEED_PLATFORM_ADMIN_PASSWORD", "smartadmin123")),
                full_name="StockSense Platform Root",
                role=UserRole.PLATFORM_ADMIN,
                is_active=True,
                is_superuser=True,
                requires_password_setup=False,
            )
            db.add(p_admin)
            db.flush()
            print("Created Platform Admin: platform_admin (platform_admin)")
        else:
            if p_admin.email != platform_email:
                p_admin.email = platform_email
            _sync_seeded_password(p_admin, "SEED_PLATFORM_ADMIN_PASSWORD", "smartadmin123")
            if verify_password("platform123", p_admin.hashed_password):
                _sync_seeded_password(p_admin, "SEED_PLATFORM_ADMIN_PASSWORD", "platform123")

        users_data = [
            ("manager@stocksense.com", "manager", "SEED_MANAGER_PASSWORD", "manager123", "Sarah Jenkins (Store Manager)", UserRole.MANAGER, False),
            ("staff@stocksense.com", "staff", "SEED_STAFF_PASSWORD", "staff123", "Alex Rivera (POS Cashier)", UserRole.STAFF, False),
        ]

        users = {}
        for email, username, env_var, dev_pwd, name, role, is_super in users_data:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                user = User(
                    email=email,
                    username=username,
                    hashed_password=get_password_hash(_resolve_seed_password(env_var, dev_pwd)),
                    full_name=name,
                    role=role,
                    is_active=True,
                    is_superuser=is_super
                )
                db.add(user)
                db.flush()
                # Store membership
                membership = StoreMembership(
                    user_id=user.id,
                    store_id=store.id,
                    role=role,
                    is_default=True
                )
                db.add(membership)
                print(f"Created user: {username} ({role.value})")
            else:
                _sync_seeded_password(user, env_var, dev_pwd)
            users[username] = user

        # 3. Categories
        categories_data = [
            ("Dairy & Refrigerated", "dairy-refrigerated", "Fresh milk, cheese, yogurt, and butter"),
            ("Bakery & Grains", "bakery-grains", "Freshly baked bread, flour, pasta, and cereals"),
            ("Beverages & Juices", "beverages-juices", "Soft drinks, cold juices, teas, and mineral water"),
            ("Fresh Produce", "fresh-produce", "Organic fruits, vegetables, and greens"),
            ("Snacks & Confectionery", "snacks-confectionery", "Chips, cookies, chocolates, and biscuits"),
            ("Canned & Pantry", "canned-pantry", "Sauces, canned vegetables, oils, and seasonings"),
        ]

        categories = {}
        for name, slug, desc in categories_data:
            cat = db.query(Category).filter(Category.store_id == store.id, Category.slug == slug).first()
            if not cat:
                cat = Category(
                    store_id=store.id,
                    name=name,
                    slug=slug,
                    description=desc,
                    is_active=True
                )
                db.add(cat)
                db.flush()
            categories[slug] = cat

        # 4. Suppliers
        suppliers_data = [
            ("Apex Food Wholesale", "Marcus Vance", "marcus@apexfoods.com", "+1-555-111-2233", "Industrial Blvd 12, Logistics Park"),
            ("FarmFresh Organics Co.", "Elena Rostova", "elena@farmfresh.org", "+1-555-333-4455", "Green Valley Farm Road 5"),
            ("Metro Beverage Distributors", "David Miller", "dmiller@metrobev.com", "+1-555-777-8899", "Harbor Dockside Pier 4"),
            ("Golden Grain Millers", "Rachel Green", "rachel@goldengrain.com", "+1-555-999-0011", "Mill Road Warehouse 8")
        ]

        suppliers = {}
        for sname, contact, email, phone, addr in suppliers_data:
            sup = db.query(Supplier).filter(Supplier.store_id == store.id, Supplier.name == sname).first()
            if not sup:
                sup = Supplier(
                    store_id=store.id,
                    name=sname,
                    contact_person=contact,
                    email=email,
                    phone=phone,
                    address=addr,
                    status=SupplierStatus.ACTIVE
                )
                db.add(sup)
                db.flush()
            suppliers[sname] = sup

        # 5. Products Catalog (Realistic grocery items)
        products_data = [
            ("Organic Whole Milk 1 Gallon", "MILK-ORG-1G", "012345678901", "dairy-refrigerated", "Apex Food Wholesale", "Horizon Valley", "gal", 2.80, 4.49, 15, 60, 4, 30),
            ("Greek Yogurt Plain 32oz", "YOG-GRK-32OZ", "012345678902", "dairy-refrigerated", "Apex Food Wholesale", "Chobani", "tub", 3.20, 5.99, 12, 40, 5, 25),
            ("Artisan Sourdough Loaf", "BREAD-SOUR-1LB", "012345678903", "bakery-grains", "Golden Grain Millers", "Boulangerie", "pcs", 1.80, 4.29, 10, 30, 3, 7),
            ("Organic Brown Eggs 12ct", "EGGS-BRN-12PK", "012345678904", "dairy-refrigerated", "FarmFresh Organics Co.", "Happy Farms", "box", 2.40, 4.89, 20, 80, 4, 21),
            ("Cold-Pressed Orange Juice 52oz", "OJ-CP-52OZ", "012345678905", "beverages-juices", "Metro Beverage Distributors", "Tropicana", "bottle", 2.60, 4.99, 15, 50, 6, 28),
            ("Sparkling Mineral Water 1L", "WATER-SPK-1L", "012345678906", "beverages-juices", "Metro Beverage Distributors", "San Pellegrino", "bottle", 0.90, 1.99, 30, 100, 7, 365),
            ("Gala Apples Fresh 3lb Bag", "APPLE-GALA-3LB", "012345678907", "fresh-produce", "FarmFresh Organics Co.", "Orchard Best", "bag", 2.10, 4.59, 10, 40, 3, 14),
            ("Organic Bananas Bunch", "BANANA-ORG-BNCH", "012345678908", "fresh-produce", "FarmFresh Organics Co.", "Dole Organic", "bunch", 0.80, 1.89, 25, 60, 2, 7),
            ("Organic Hass Avocados 4ct", "AVOCADO-HASS-4P", "012345678909", "fresh-produce", "FarmFresh Organics Co.", "Mission", "pack", 2.20, 4.99, 12, 35, 3, 10),
            ("Sea Salt Kettle Potato Chips 8oz", "CHIP-SEASALT-8Z", "012345678910", "snacks-confectionery", "Apex Food Wholesale", "Kettle Brand", "bag", 1.60, 3.79, 18, 50, 7, 180),
            ("Extra Virgin Olive Oil 750ml", "OIL-EVOO-750ML", "012345678911", "canned-pantry", "Apex Food Wholesale", "Filippo Berio", "bottle", 5.50, 9.99, 10, 30, 10, 540),
            ("Organic Pasta Spaghetti 16oz", "PASTA-SPAG-16OZ", "012345678912", "bakery-grains", "Golden Grain Millers", "Barilla Organic", "box", 1.10, 2.49, 25, 80, 7, 720),
        ]

        products = {}
        today = date.today()

        for name, sku, barcode, cat_slug, sup_name, brand, unit, p_price, s_price, min_stock, reorder_q, lead_t, shelf_life_days in products_data:
            prod = db.query(Product).filter(Product.store_id == store.id, Product.sku == sku).first()
            if not prod:
                cat = categories[cat_slug]
                prod = Product(
                    store_id=store.id,
                    category_id=cat.id,
                    name=name,
                    sku=sku,
                    barcode=barcode,
                    brand=brand,
                    unit=unit,
                    purchase_price=p_price,
                    selling_price=s_price,
                    tax_percentage=8.0,
                    min_stock_level=min_stock,
                    reorder_quantity=reorder_q,
                    status=ProductStatus.ACTIVE
                )
                db.add(prod)
                db.flush()

                # Link supplier
                sup = suppliers[sup_name]
                sp = SupplierProduct(
                    supplier_id=sup.id,
                    product_id=prod.id,
                    supplier_sku=f"SUP-{sku}",
                    lead_time_days=lead_t,
                    last_purchase_price=p_price
                )
                db.add(sp)

                # Create 2 Batches per product (FEFO testing: Batch 1 expiring earlier, Batch 2 later)
                # Batch 1 (Active stock)
                exp1 = today + timedelta(days=shelf_life_days)
                qty1 = reorder_q
                batch1 = StockBatch(
                    store_id=store.id,
                    product_id=prod.id,
                    batch_number=f"B-{sku[:6]}-01",
                    manufacturing_date=today - timedelta(days=10),
                    expiry_date=exp1,
                    received_quantity=qty1,
                    current_quantity=qty1,
                    purchase_cost=p_price,
                    status=BatchStatus.ACTIVE
                )
                db.add(batch1)
                db.flush()

                # Batch 2 (Near-expiry test for selected products like Sourdough or Milk)
                if "SOUR" in sku or "AVOCADO" in sku:
                    exp2 = today + timedelta(days=5)  # Near expiry (< 30 days)
                elif "BANANA" in sku:
                    exp2 = today - timedelta(days=2)  # Expired batch
                else:
                    exp2 = today + timedelta(days=shelf_life_days + 45)

                qty2 = 15
                batch2 = StockBatch(
                    store_id=store.id,
                    product_id=prod.id,
                    batch_number=f"B-{sku[:6]}-02",
                    manufacturing_date=today - timedelta(days=20),
                    expiry_date=exp2,
                    received_quantity=qty2,
                    current_quantity=qty2 if exp2 >= today else 5,
                    purchase_cost=p_price,
                    status=BatchStatus.EXPIRED if exp2 < today else BatchStatus.ACTIVE
                )
                db.add(batch2)
                db.flush()

                total_stock = qty1 + (qty2 if exp2 >= today else 5)

                # Inventory record
                inv = Inventory(
                    store_id=store.id,
                    product_id=prod.id,
                    quantity_on_hand=total_stock,
                    quantity_reserved=0,
                    quantity_damaged=0
                )
                db.add(inv)

                # Initial stock movement
                init_seed_dt = datetime.combine(today - timedelta(days=31), datetime.min.time(), tzinfo=timezone.utc)
                mv = StockMovement(
                    store_id=store.id,
                    product_id=prod.id,
                    batch_id=batch1.id,
                    movement_type=MovementType.STOCK_IN,
                    quantity=total_stock,
                    previous_quantity=0,
                    new_quantity=total_stock,
                    unit_cost=p_price,
                    reference_type="initial_seed",
                    notes="Initial system seed batch",
                    performed_by_user_id=users["manager"].id,
                    created_at=init_seed_dt,
                    updated_at=init_seed_dt
                )
                db.add(mv)

            products[sku] = prod

        db.commit()
        print("Products, Suppliers, Batches and Inventories initialized.")

        # 6. Generate Realistic Historical Sales Data (30 days) for ML Demand Forecasting and Charts
        total_existing_sales = db.query(Sale).filter(Sale.store_id == store.id).count()
        if total_existing_sales < 10:
            print("Generating 30 days of historical sales transactions for realistic ML & Analytics...")
            random.seed(42)
            cashier_id = users["staff"].id

            all_prods = list(products.values())
            batch_lookup = {b.product_id: b for b in db.query(StockBatch).filter(StockBatch.store_id == store.id).all()}
            invoice_counter = 1000

            for d in range(30, 0, -1):
                day_date = today - timedelta(days=d)
                # Weekends have slightly more volume
                is_weekend = day_date.weekday() in [5, 6]
                orders_count = random.randint(3, 5) if is_weekend else random.randint(2, 3)

                for order_idx in range(orders_count):
                    invoice_counter += 1
                    inv_num = f"INV-{day_date.strftime('%Y%m%d')}-{invoice_counter:04d}"
                    created_dt = datetime.combine(
                        day_date,
                        datetime.min.time()
                    ) + timedelta(hours=random.randint(8, 20), minutes=random.randint(0, 59))
                    created_dt = created_dt.replace(tzinfo=timezone.utc)

                    # 1 to 3 items per sale
                    num_items = random.randint(1, 3)
                    selected_prods = random.sample(all_prods, min(num_items, len(all_prods)))

                    sale = Sale(
                        store_id=store.id,
                        invoice_number=inv_num,
                        customer_name=random.choice(["Walk-in Customer", "Emma Watson", "John Doe", "Sarah Connor", "Michael Scott"]),
                        customer_phone="+1-555-0199",
                        subtotal=0.0,
                        discount_amount=0.0,
                        tax_amount=0.0,
                        total_amount=0.0,
                        total_cost_amount=0.0,
                        payment_method=random.choice([PaymentMethod.CASH, PaymentMethod.CARD, PaymentMethod.CARD, PaymentMethod.UPI]),
                        payment_status=PaymentStatus.PAID,
                        cashier_user_id=cashier_id,
                        notes="Retail sale checkout",
                        created_at=created_dt,
                        updated_at=created_dt
                    )
                    db.add(sale)

                    sub = 0.0
                    cost_tot = 0.0
                    tax_tot = 0.0

                    for p in selected_prods:
                        # Quantity 1 to 3
                        qty = random.randint(1, 3)
                        u_price = float(p.selling_price)
                        c_price = float(p.purchase_price)
                        line_tot = qty * u_price
                        line_tax = line_tot * 0.08
                        line_cost = qty * c_price

                        sale_item = SaleItem(
                            sale=sale,
                            product_id=p.id,
                            quantity=qty,
                            unit_price=u_price,
                            discount=0.0,
                            tax_amount=line_tax,
                            total_price=line_tot + line_tax,
                            cost_price=line_cost,
                            created_at=created_dt,
                            updated_at=created_dt
                        )
                        db.add(sale_item)

                        # Pick first batch from cache
                        first_batch = batch_lookup.get(p.id)
                        if first_batch:
                            alloc = SaleBatchAllocation(
                                sale_item=sale_item,
                                batch_id=first_batch.id,
                                quantity=qty,
                                unit_cost=c_price,
                                created_at=created_dt,
                                updated_at=created_dt
                            )
                            db.add(alloc)

                        # Record historical stock movement for sale
                        mv_sale = StockMovement(
                            store_id=store.id,
                            product_id=p.id,
                            batch_id=first_batch.id if first_batch else None,
                            movement_type=MovementType.SALE,
                            quantity=-qty,
                            previous_quantity=50,
                            new_quantity=50 - qty,
                            unit_cost=c_price,
                            reference_type="sale",
                            reference_id=inv_num,
                            notes=f"Sold {qty} units under invoice {inv_num}",
                            performed_by_user_id=cashier_id,
                            created_at=created_dt,
                            updated_at=created_dt
                        )
                        db.add(mv_sale)

                        sub += line_tot
                        tax_tot += line_tax
                        cost_tot += line_cost

                    sale.subtotal = sub
                    sale.tax_amount = tax_tot
                    sale.total_amount = sub + tax_tot
                    sale.total_cost_amount = cost_tot

                db.commit()
            print(f"Generated {invoice_counter - 1000} historical sales records across 30 days.")

        # 7. Create Sample Purchase Orders
        po_count = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store.id).count()
        if po_count == 0:
            po = PurchaseOrder(
                store_id=store.id,
                po_number=f"PO-{today.year}-0001",
                supplier_id=list(suppliers.values())[0].id,
                status=PurchaseOrderStatus.PENDING,
                subtotal=280.0,
                tax_amount=22.4,
                total_amount=302.4,
                expected_delivery_date=today + timedelta(days=3),
                notes="Weekly restock for Dairy & Produce",
                created_by_user_id=users["manager"].id
            )
            db.add(po)
            db.flush()

            prod1 = list(products.values())[0]
            po_item = PurchaseOrderItem(
                purchase_order_id=po.id,
                product_id=prod1.id,
                quantity_ordered=50,
                quantity_received=0,
                unit_cost=float(prod1.purchase_price),
                tax_rate=8.0,
                total_cost=50 * float(prod1.purchase_price) * 1.08
            )
            db.add(po_item)
            db.commit()
            print("Created sample pending purchase order: PO-2026-0001")

        # 7.1 Historical Purchase Receipts & Adjustments for Activity Calendar testing
        gr_count = db.query(GoodsReceipt).filter(GoodsReceipt.store_id == store.id).count()
        if gr_count == 0:
            # Historical PO 2 weeks ago
            po_hist_date = today - timedelta(days=16)
            po_hist = PurchaseOrder(
                store_id=store.id,
                po_number=f"PO-{today.year}-0002",
                supplier_id=list(suppliers.values())[0].id,
                status=PurchaseOrderStatus.RECEIVED,
                subtotal=168.0,
                tax_amount=13.44,
                total_amount=181.44,
                expected_delivery_date=po_hist_date,
                notes="Mid-month replenishment",
                created_by_user_id=users["manager"].id,
                created_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(po_hist)
            db.flush()

            prod_milk = list(products.values())[0]
            po_item_hist = PurchaseOrderItem(
                purchase_order_id=po_hist.id,
                product_id=prod_milk.id,
                quantity_ordered=60,
                quantity_received=60,
                unit_cost=float(prod_milk.purchase_price),
                tax_rate=8.0,
                total_cost=60 * float(prod_milk.purchase_price) * 1.08,
                created_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(po_item_hist)
            db.flush()

            gr = GoodsReceipt(
                store_id=store.id,
                purchase_order_id=po_hist.id,
                receipt_number="GRN-2026-0001",
                received_date=po_hist_date,
                notes="Standard intake verified",
                received_by_user_id=users["manager"].id,
                created_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(gr)
            db.flush()

            gr_item = GoodsReceiptItem(
                goods_receipt_id=gr.id,
                purchase_order_item_id=po_item_hist.id,
                product_id=prod_milk.id,
                quantity_received=60,
                batch_number="B-MILK-HIST01",
                manufacturing_date=po_hist_date - timedelta(days=2),
                expiry_date=po_hist_date + timedelta(days=25),
                unit_cost=float(prod_milk.purchase_price),
                created_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(gr_item)

            mv_gr = StockMovement(
                store_id=store.id,
                product_id=prod_milk.id,
                movement_type=MovementType.PURCHASE,
                quantity=60,
                previous_quantity=30,
                new_quantity=90,
                unit_cost=float(prod_milk.purchase_price),
                reference_type="purchase_order",
                reference_id=po_hist.po_number,
                notes=f"Received against {po_hist.po_number}",
                performed_by_user_id=users["manager"].id,
                created_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(po_hist_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(mv_gr)

            # Historical Damaged stock write-off (6 days ago)
            dam_date = today - timedelta(days=6)
            prod_banana = [p for p in products.values() if "BANANA" in p.sku][0]
            mv_dam = StockMovement(
                store_id=store.id,
                product_id=prod_banana.id,
                movement_type=MovementType.DAMAGE,
                quantity=-4,
                previous_quantity=45,
                new_quantity=41,
                unit_cost=float(prod_banana.purchase_price),
                reference_type="manual_adjustment",
                reference_id="SPOILAGE_DISPOSAL",
                notes="Overripe fruit discarded per audit",
                performed_by_user_id=users["manager"].id,
                created_at=datetime.combine(dam_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(dam_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(mv_dam)

            # Customer return restock (3 days ago)
            ret_date = today - timedelta(days=3)
            prod_water = [p for p in products.values() if "WATER" in p.sku][0]
            mv_ret = StockMovement(
                store_id=store.id,
                product_id=prod_water.id,
                movement_type=MovementType.RETURN,
                quantity=2,
                previous_quantity=60,
                new_quantity=62,
                unit_cost=float(prod_water.purchase_price),
                reference_type="sale_return",
                reference_id="RET-20261123-0001",
                notes="Unopened bottles returned by customer",
                performed_by_user_id=users["staff"].id,
                created_at=datetime.combine(ret_date, datetime.min.time(), tzinfo=timezone.utc),
                updated_at=datetime.combine(ret_date, datetime.min.time(), tzinfo=timezone.utc)
            )
            db.add(mv_ret)
            db.commit()
            print("Seeded historical GoodsReceipt, Damaged write-off, and Customer Return movements.")

        # 8. Trigger Smart Alerts Sync
        NotificationService.sync_alerts(db, store)
        print("Smart notifications synchronized.")

        print("Database seeding completed successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

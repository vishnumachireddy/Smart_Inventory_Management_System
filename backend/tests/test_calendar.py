from datetime import date, datetime, timedelta, timezone
from app.models.catalog import Category, Product, ProductStatus
from app.models.inventory import Inventory, StockBatch, StockMovement, MovementType, BatchStatus
from app.models.sales import Sale, SaleItem, PaymentMethod, PaymentStatus


def test_activity_calendar_monthly_structure(client, db, test_store, admin_headers):
    # Setup Category & Product
    cat = Category(store_id=test_store.id, name="Beverages", slug="beverages", is_active=True)
    db.add(cat)
    db.flush()

    prod = Product(
        store_id=test_store.id,
        category_id=cat.id,
        name="Cold Brew Coffee",
        sku="COFFEE-CB-01",
        barcode="1122334455",
        purchase_price=2.00,
        selling_price=4.50,
        min_stock_level=10,
        status=ProductStatus.ACTIVE
    )
    db.add(prod)
    db.flush()

    inv = Inventory(store_id=test_store.id, product_id=prod.id, quantity_on_hand=50)
    db.add(inv)

    # Add historical stock movements in Nov 2026
    # 1. Received stock on Nov 5, 2026
    d1 = datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc)
    mv1 = StockMovement(
        store_id=test_store.id,
        product_id=prod.id,
        movement_type=MovementType.PURCHASE,
        quantity=30,
        previous_quantity=20,
        new_quantity=50,
        unit_cost=2.00,
        reference_type="po",
        reference_id="PO-TEST-001",
        created_at=d1,
        updated_at=d1
    )
    db.add(mv1)

    # 2. Sold stock on Nov 10, 2026
    d2 = datetime(2026, 11, 10, 14, 30, tzinfo=timezone.utc)
    sale = Sale(
        store_id=test_store.id,
        invoice_number="INV-TEST-001",
        customer_name="John Doe",
        subtotal=18.00,
        total_amount=18.00,
        total_cost_amount=8.00,
        payment_method=PaymentMethod.CASH,
        payment_status=PaymentStatus.PAID,
        created_at=d2,
        updated_at=d2
    )
    db.add(sale)
    db.flush()

    sale_item = SaleItem(
        sale_id=sale.id,
        product_id=prod.id,
        quantity=4,
        unit_price=4.50,
        total_price=18.00,
        cost_price=2.00,
        created_at=d2,
        updated_at=d2
    )
    db.add(sale_item)

    mv2 = StockMovement(
        store_id=test_store.id,
        product_id=prod.id,
        movement_type=MovementType.SALE,
        quantity=-4,
        previous_quantity=50,
        new_quantity=46,
        unit_cost=2.00,
        reference_type="sale",
        reference_id=sale.invoice_number,
        created_at=d2,
        updated_at=d2
    )
    db.add(mv2)

    # 3. Damaged stock write-off on Nov 15, 2026
    d3 = datetime(2026, 11, 15, 9, 15, tzinfo=timezone.utc)
    mv3 = StockMovement(
        store_id=test_store.id,
        product_id=prod.id,
        movement_type=MovementType.DAMAGE,
        quantity=-2,
        previous_quantity=46,
        new_quantity=44,
        unit_cost=2.00,
        reference_type="manual_adjustment",
        reference_id="SPOILAGE",
        notes="Damaged can written off",
        created_at=d3,
        updated_at=d3
    )
    db.add(mv3)
    db.commit()

    # Query Monthly Activity Calendar API
    response = client.get(
        "/api/v1/inventory/activity-calendar?year=2026&month=11",
        headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["year"] == 2026
    assert data["month"] == 11
    assert data["store_id"] == test_store.id
    assert len(data["days"]) == 30  # November has 30 days

    # Verify reconciliation formula across every single day:
    # closing == opening + received - sold - expired + adjustments
    for day in data["days"]:
        assert day["reconciliation_valid"] is True
        calc_closing = (
            day["opening_stock"]
            + day["received"]
            - day["sold"]
            - day["expired"]
            + day["adjustments"]
        )
        assert day["closing_stock"] == calc_closing

    # Day 5 (Received 30)
    day5 = data["days"][4]
    assert day5["day_number"] == 5
    assert day5["received"] == 30

    # Day 10 (Sold 4)
    day10 = data["days"][9]
    assert day10["day_number"] == 10
    assert day10["sold"] == 4

    # Day 15 (Expired / Damaged 2)
    day15 = data["days"][14]
    assert day15["day_number"] == 15
    assert day15["expired"] == 2
    assert day15["status"] == "critical"  # Expired/damaged triggers critical


def test_activity_calendar_daily_detail(client, db, test_store, admin_headers):
    # Setup Category, Product & Sale for Nov 10, 2026
    cat = Category(store_id=test_store.id, name="Beverages 2", slug="beverages-2", is_active=True)
    db.add(cat)
    db.flush()

    prod = Product(
        store_id=test_store.id,
        category_id=cat.id,
        name="Cold Brew Coffee",
        sku="COFFEE-CB-02",
        barcode="1122334456",
        purchase_price=2.00,
        selling_price=4.50,
        min_stock_level=10,
        status=ProductStatus.ACTIVE
    )
    db.add(prod)
    db.flush()

    inv = Inventory(store_id=test_store.id, product_id=prod.id, quantity_on_hand=50)
    db.add(inv)

    d2 = datetime(2026, 11, 10, 14, 30, tzinfo=timezone.utc)
    sale = Sale(
        store_id=test_store.id,
        invoice_number="INV-TEST-002",
        customer_name="John Doe",
        subtotal=18.00,
        total_amount=18.00,
        total_cost_amount=8.00,
        payment_method=PaymentMethod.CASH,
        payment_status=PaymentStatus.PAID,
        created_at=d2,
        updated_at=d2
    )
    db.add(sale)
    db.flush()

    sale_item = SaleItem(
        sale_id=sale.id,
        product_id=prod.id,
        quantity=4,
        unit_price=4.50,
        total_price=18.00,
        cost_price=2.00,
        created_at=d2,
        updated_at=d2
    )
    db.add(sale_item)

    mv2 = StockMovement(
        store_id=test_store.id,
        product_id=prod.id,
        movement_type=MovementType.SALE,
        quantity=-4,
        previous_quantity=50,
        new_quantity=46,
        unit_cost=2.00,
        reference_type="sale",
        reference_id=sale.invoice_number,
        created_at=d2,
        updated_at=d2
    )
    db.add(mv2)
    db.commit()

    # Query Day Detail on Nov 10, 2026
    response = client.get(
        "/api/v1/inventory/activity-calendar/2026-11-10",
        headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["date"] == "2026-11-10"
    assert data["reconciliation_verified"] is True
    assert "Closing" in data["reconciliation_formula"]
    assert len(data["sales"]) >= 1
    assert data["sales"][0]["product_name"] == "Cold Brew Coffee"
    assert data["sales"][0]["quantity"] == 4
    assert len(data["movements"]) >= 1


def test_activity_calendar_filters(client, db, test_store, admin_headers):
    # Query with non-existent category
    response = client.get(
        "/api/v1/inventory/activity-calendar?year=2026&month=11&category_id=99999",
        headers=admin_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["days"]) == 30
    assert data["total_received"] == 0
    assert data["total_sold"] == 0


def test_activity_calendar_invalid_date(client, admin_headers):
    response = client.get(
        "/api/v1/inventory/activity-calendar/not-a-valid-date",
        headers=admin_headers
    )
    assert response.status_code == 400


def test_activity_calendar_unauthorized(client):
    response = client.get("/api/v1/inventory/activity-calendar?year=2026&month=11")
    assert response.status_code == 401

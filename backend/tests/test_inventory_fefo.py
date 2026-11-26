from datetime import date, timedelta
from app.models.inventory import StockBatch, BatchStatus, Inventory


def test_category_and_product_crud(client, admin_headers):
    # 1. Create Category
    cat_res = client.post(
        "/api/v1/categories",
        json={"name": "Test Bakery", "description": "Fresh bread and pastries"},
        headers=admin_headers
    )
    assert cat_res.status_code == 201
    cat_data = cat_res.json()
    assert cat_data["name"] == "Test Bakery"
    cat_id = cat_data["id"]

    # 2. Create Product with initial stock
    prod_payload = {
        "name": "French Baguette",
        "category_id": cat_id,
        "sku": "BREAD-FR-BAG",
        "barcode": "123456789",
        "unit": "pcs",
        "purchase_price": 1.50,
        "selling_price": 3.49,
        "tax_percentage": 8.0,
        "min_stock_level": 10,
        "reorder_quantity": 40,
        "initial_stock": 25,
        "initial_batch_number": "BATCH-BAG-01",
        "initial_expiry_date": (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    }
    prod_res = client.post("/api/v1/products", json=prod_payload, headers=admin_headers)
    assert prod_res.status_code == 201
    prod_data = prod_res.json()
    assert prod_data["sku"] == "BREAD-FR-BAG"
    assert prod_data["quantity_available"] == 25

    # 3. Duplicate SKU must be rejected
    dup_res = client.post("/api/v1/products", json=prod_payload, headers=admin_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]


def test_fefo_checkout_allocation(client, admin_headers, db, test_store):
    """
    Test FEFO: Two batches exist.
    Batch 1: expires in 5 days (earliest), quantity 10
    Batch 2: expires in 30 days (later), quantity 20
    Selling 15 units should allocate 10 from Batch 1 and 5 from Batch 2.
    """
    # 1. Create Category & Product with first batch
    cat_res = client.post("/api/v1/categories", json={"name": "Dairy FEFO"}, headers=admin_headers)
    cat_id = cat_res.json()["id"]

    prod_res = client.post("/api/v1/products", json={
        "name": "Fresh Whole Milk",
        "category_id": cat_id,
        "sku": "MILK-FEFO-TEST",
        "purchase_price": 2.00,
        "selling_price": 4.00,
        "min_stock_level": 5,
        "reorder_quantity": 20,
        "initial_stock": 10,
        "initial_batch_number": "BATCH-EARLY-EXP",
        "initial_expiry_date": (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    }, headers=admin_headers)
    prod_id = prod_res.json()["id"]

    # 2. Add second batch explicitly into DB with 20 units
    batch2 = StockBatch(
        store_id=test_store.id,
        product_id=prod_id,
        batch_number="BATCH-LATER-EXP",
        manufacturing_date=date.today(),
        expiry_date=date.today() + timedelta(days=30),
        received_quantity=20,
        current_quantity=20,
        purchase_cost=2.00,
        status=BatchStatus.ACTIVE
    )
    db.add(batch2)
    inv = db.query(Inventory).filter(Inventory.store_id == test_store.id, Inventory.product_id == prod_id).first()
    inv.quantity_on_hand += 20
    db.commit()

    # 3. Process checkout of 15 units
    checkout_res = client.post("/api/v1/sales/checkout", json={
        "customer_name": "Test Customer",
        "payment_method": "cash",
        "items": [
            {"product_id": prod_id, "quantity": 15, "unit_price": 4.00, "discount": 0}
        ]
    }, headers=admin_headers)
    assert checkout_res.status_code == 201
    sale_data = checkout_res.json()
    assert sale_data["total_amount"] > 0
    # Check that allocations were made from both batches
    allocations = sale_data["items"][0]["batch_allocations"]
    assert len(allocations) == 2
    assert allocations[0]["quantity"] == 10  # Earlier batch exhausted
    assert allocations[1]["quantity"] == 5   # Later batch partial

    # 4. Attempting to sell more than remaining (15 remaining, try to buy 20) must fail
    fail_res = client.post("/api/v1/sales/checkout", json={
        "customer_name": "Overbuyer",
        "items": [{"product_id": prod_id, "quantity": 20}]
    }, headers=admin_headers)
    assert fail_res.status_code == 400
    assert "Insufficient stock" in fail_res.json()["detail"]

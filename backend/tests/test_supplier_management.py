import pytest
from app.models.catalog import Product, Category
from app.models.inventory import Inventory


def test_supplier_registration_and_duplicate_check(client, admin_headers, test_store):
    # Register ABC Distributors
    sup_payload = {
        "name": "ABC Distributors Test",
        "contact_person": "Arthur Dent",
        "phone": "+1-555-0199",
        "email": "orders@abcdist.com",
        "alternate_phone": "+1-555-0198",
        "address": "42 Galactic Way",
        "city": "Metropolis",
        "state": "NY",
        "postal_code": "10001",
        "tax_id": "GST-ABC-999",
        "website": "https://abcdist.com",
        "notes": "Primary wholesale grocery supplier.",
        "status": "active"
    }

    res = client.post("/api/v1/suppliers", json=sup_payload, headers=admin_headers)
    assert res.status_code == 201, res.text
    abc_data = res.json()
    assert abc_data["name"] == "ABC Distributors Test"
    assert abc_data["contact_person"] == "Arthur Dent"
    assert abc_data["alternate_phone"] == "+1-555-0198"
    assert abc_data["tax_id"] == "GST-ABC-999"

    # Test Duplicate check
    dup_res = client.post("/api/v1/suppliers", json=sup_payload, headers=admin_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"].lower()


def test_product_supplier_relationship_workflow(client, db, test_store, admin_headers):
    # 1. Create suppliers ABC and XYZ
    abc_res = client.post("/api/v1/suppliers", json={
        "name": "ABC Distributors",
        "contact_person": "Marcus Vance",
        "phone": "+1-555-0101",
        "email": "abc@distributors.com",
        "status": "active"
    }, headers=admin_headers)
    assert abc_res.status_code == 201
    abc_id = abc_res.json()["id"]

    xyz_res = client.post("/api/v1/suppliers", json={
        "name": "XYZ Wholesale",
        "contact_person": "Elena Rostova",
        "phone": "+1-555-0102",
        "email": "xyz@wholesale.com",
        "status": "active"
    }, headers=admin_headers)
    assert xyz_res.status_code == 201
    xyz_id = xyz_res.json()["id"]

    # 2. Create products: Olive Oil, Basmati Rice, Wheat Flour
    cat = db.query(Category).filter(Category.store_id == test_store.id).first()
    if not cat:
        cat = Category(store_id=test_store.id, name="Groceries", slug="groceries")
        db.add(cat)
        db.commit()

    def make_product(name, sku, price):
        p = Product(
            store_id=test_store.id,
            category_id=cat.id,
            name=name,
            sku=sku,
            purchase_price=price,
            selling_price=price * 1.4,
            unit="pcs",
            min_stock_level=10,
            reorder_quantity=20
        )
        db.add(p)
        db.flush()
        inv = Inventory(store_id=test_store.id, product_id=p.id, quantity_on_hand=50, quantity_reserved=0, quantity_damaged=0)
        db.add(inv)
        db.commit()
        return p.id

    p1 = make_product("Olive Oil 1L", "SKU-OIL-01", 12.0)
    p2 = make_product("Basmati Rice 5kg", "SKU-RICE-01", 8.0)
    p3 = make_product("Wheat Flour 10kg", "SKU-FLOUR-01", 5.0)

    # 3. Associate Olive Oil, Basmati Rice, Wheat Flour with ABC Distributors
    link1 = client.post(f"/api/v1/suppliers/{abc_id}/products", json={
        "product_id": p1,
        "supplier_product_code": "ABC-OIL-99",
        "purchase_price": 11.50,
        "lead_time_days": 4,
        "minimum_order_quantity": 25,
        "is_preferred": True
    }, headers=admin_headers)
    assert link1.status_code == 201
    assert link1.json()["is_preferred"] is True
    assert link1.json()["purchase_price"] == 11.50
    assert link1.json()["minimum_order_quantity"] == 25

    link2 = client.post(f"/api/v1/suppliers/{abc_id}/products", json={
        "product_id": p2,
        "supplier_product_code": "ABC-RICE-99",
        "purchase_price": 7.50,
        "lead_time_days": 6,
        "minimum_order_quantity": 10,
        "is_preferred": True
    }, headers=admin_headers)
    assert link2.status_code == 201

    link3 = client.post(f"/api/v1/suppliers/{abc_id}/products", json={
        "product_id": p3,
        "supplier_product_code": "ABC-FLOUR-99",
        "purchase_price": 4.80,
        "lead_time_days": 5,
        "minimum_order_quantity": 50,
        "is_preferred": True
    }, headers=admin_headers)
    assert link3.status_code == 201

    # 4. Verify these products appear in ABC's Supplier Profile
    abc_profile = client.get(f"/api/v1/suppliers/{abc_id}", headers=admin_headers)
    assert abc_profile.status_code == 200
    abc_data = abc_profile.json()
    assert abc_data["products_supplied_count"] == 3
    supplied_ids = [item["product_id"] for item in abc_data["products"]]
    assert p1 in supplied_ids
    assert p2 in supplied_ids
    assert p3 in supplied_ids

    # 5. Open each product and verify ABC appears in its supplier information
    for pid in [p1, p2, p3]:
        p_sups = client.get(f"/api/v1/products/{pid}/suppliers", headers=admin_headers)
        assert p_sups.status_code == 200
        sup_ids = [s["supplier_id"] for s in p_sups.json()]
        assert abc_id in sup_ids

    # 6. Associate Olive Oil with second supplier XYZ Wholesale
    xyz_link = client.post(f"/api/v1/suppliers/{xyz_id}/products", json={
        "product_id": p1,
        "supplier_product_code": "XYZ-OIL-100",
        "purchase_price": 12.20,
        "lead_time_days": 8,
        "minimum_order_quantity": 10,
        "is_preferred": False
    }, headers=admin_headers)
    assert xyz_link.status_code == 201
    assert xyz_link.json()["is_preferred"] is False

    # 7. Verify ABC remains preferred for Olive Oil and XYZ is alternative
    p1_sups = client.get(f"/api/v1/products/{p1}/suppliers", headers=admin_headers).json()
    assert len(p1_sups) == 2
    abc_entry = next(s for s in p1_sups if s["supplier_id"] == abc_id)
    xyz_entry = next(s for s in p1_sups if s["supplier_id"] == xyz_id)
    assert abc_entry["is_preferred"] is True
    assert xyz_entry["is_preferred"] is False

    # 8. Set XYZ as preferred supplier and verify ABC is automatically set to not preferred
    client.put(f"/api/v1/suppliers/{xyz_id}/products/{p1}", json={"is_preferred": True}, headers=admin_headers)
    p1_sups_updated = client.get(f"/api/v1/products/{p1}/suppliers", headers=admin_headers).json()
    abc_entry2 = next(s for s in p1_sups_updated if s["supplier_id"] == abc_id)
    xyz_entry2 = next(s for s in p1_sups_updated if s["supplier_id"] == xyz_id)
    assert xyz_entry2["is_preferred"] is True
    assert abc_entry2["is_preferred"] is False

    # Switch ABC back to preferred
    client.put(f"/api/v1/suppliers/{abc_id}/products/{p1}", json={"is_preferred": True}, headers=admin_headers)
    p1_sups_final = client.get(f"/api/v1/products/{p1}/suppliers", headers=admin_headers).json()
    abc_entry3 = next(s for s in p1_sups_final if s["supplier_id"] == abc_id)
    assert abc_entry3["is_preferred"] is True

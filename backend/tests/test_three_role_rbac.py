from urllib.parse import urlparse, parse_qs
from app.core.security import get_password_hash, create_access_token
from app.models.auth import User, Store, StoreMembership, UserRole
from app.models.catalog import Category, Product
from app.models.inventory import Inventory, StockBatch
from app.models.sales import Sale, SaleItem, PaymentMethod, PaymentStatus
from datetime import date, timedelta


def _make_store(db, name, code, is_active=True):
    s = Store(name=name, code=code, currency="USD", tax_rate=0.08, is_active=is_active)
    db.add(s)
    db.flush()
    return s


def _make_user(db, email, username, full_name, role, store=None, is_active=True):
    u = User(
        email=email,
        username=username,
        hashed_password=get_password_hash("password123"),
        full_name=full_name,
        role=role,
        is_active=is_active,
        is_superuser=(role == UserRole.PLATFORM_ADMIN),
        requires_password_setup=False,
    )
    db.add(u)
    db.flush()
    if store is not None:
        db.add(StoreMembership(user_id=u.id, store_id=store.id, role=role, is_default=True))
    db.flush()
    return u


def _hdr(user, store=None):
    tok = create_access_token(subject=user.id, claims={"role": user.role.value, "email": user.email})
    headers = {"Authorization": f"Bearer {tok}"}
    if store is not None:
        headers["X-Store-Id"] = str(store.id)
    return headers


def test_manager_staff_management_colleague_isolation_and_escalation_blocks(client, db, test_store):
    mgr1 = _make_user(db, "mgr_alpha@s1.example", "mgr_alpha", "Alpha Manager", UserRole.MANAGER, store=test_store)
    mgr2 = _make_user(db, "mgr_beta@s1.example", "mgr_beta", "Beta Colleague", UserRole.MANAGER, store=test_store)
    store2 = _make_store(db, "Other Tenant Store", "OTH-002")
    other_staff = _make_user(db, "other_staff@s2.example", "other_staff", "Other Store Staff", UserRole.STAFF, store=store2)
    db.commit()

    hdr = _hdr(mgr1, test_store)

    # 1. Manager creates Staff via invitation
    create_res = client.post("/api/v1/users", json={
        "email": "new_cashier@s1.example",
        "username": "new_cashier",
        "full_name": "New Cashier",
        "role": "staff",
    }, headers=hdr)
    assert create_res.status_code == 201, create_res.text
    created_data = create_res.json()
    staff_id = created_data["id"]
    assert created_data["role"] == "staff"
    assert created_data["requires_password_setup"] is True
    token = parse_qs(urlparse(created_data["activation_url"]).query)["token"][0]

    # Activate newly invited Staff
    act_res = client.post("/api/v1/invitations/activate", json={"token": token, "password": "CashierPass123!"})
    assert act_res.status_code == 200
    assert act_res.json()["login_portal"] == "/staff/login"

    # 2. Manager sees Staff & read-only Other Managers (strictly id, full_name, email only)
    team_res = client.get("/api/v1/users", headers=hdr)
    assert team_res.status_code == 200, team_res.text
    team = team_res.json()
    assert any(s["id"] == staff_id for s in team["staff"])
    assert all(s["id"] != other_staff.id for s in team["staff"])
    assert len(team["other_managers"]) == 1
    colleague = team["other_managers"][0]
    assert set(colleague.keys()) == {"id", "full_name", "email"}
    assert colleague["email"] == "mgr_beta@s1.example"

    # 3. Manager views & edits own Staff details
    assert client.get(f"/api/v1/users/{staff_id}", headers=hdr).status_code == 200
    edit_res = client.put(f"/api/v1/users/{staff_id}", json={
        "full_name": "Updated Cashier Name",
        "email": "updated_cashier@s1.example",
    }, headers=hdr)
    assert edit_res.status_code == 200
    assert edit_res.json()["full_name"] == "Updated Cashier Name"

    # 4. Manager deactivates and reactivates Staff
    assert client.put(f"/api/v1/users/{staff_id}/status?is_active=false", headers=hdr).status_code == 200
    assert client.post("/api/v1/auth/staff-login", json={"username_or_email": "new_cashier", "password": "CashierPass123!"}).status_code == 400
    assert client.put(f"/api/v1/users/{staff_id}/status?is_active=true", headers=hdr).status_code == 200

    # 5. Manager CANNOT create another Manager or Platform Admin (403)
    assert client.post("/api/v1/users", json={
        "email": "rogue_mgr@s1.example", "username": "rogue_mgr", "full_name": "Rogue", "role": "manager"
    }, headers=hdr).status_code == 403
    assert client.post("/api/v1/users", json={
        "email": "rogue_plat@s1.example", "username": "rogue_plat", "full_name": "Rogue", "role": "platform_admin"
    }, headers=hdr).status_code == 403

    # 6. Manager CANNOT promote Staff to Manager or modify colleague Manager (403)
    assert client.put(f"/api/v1/users/{staff_id}/role?role=manager", headers=hdr).status_code == 403
    assert client.put(f"/api/v1/users/{staff_id}", json={"role": "manager"}, headers=hdr).status_code == 403
    assert client.get(f"/api/v1/users/{mgr2.id}", headers=hdr).status_code == 403
    assert client.put(f"/api/v1/users/{mgr2.id}", json={"full_name": "Hacked"}, headers=hdr).status_code == 403
    assert client.put(f"/api/v1/users/{mgr2.id}/status?is_active=false", headers=hdr).status_code == 403
    assert client.delete(f"/api/v1/users/{mgr2.id}", headers=hdr).status_code == 403

    # 7. Manager CANNOT access other store via header, path, or user IDs
    assert client.get("/api/v1/products", headers={"Authorization": hdr["Authorization"], "X-Store-Id": str(store2.id)}).status_code == 403
    assert client.put(f"/api/v1/auth/stores/{store2.id}", json={"name": "Hijacked"}, headers=hdr).status_code == 403
    assert client.get(f"/api/v1/users/{other_staff.id}", headers=hdr).status_code == 404

    # 8. Unreferenced Staff is cleanly deleted
    del_clean = client.delete(f"/api/v1/users/{staff_id}", headers=hdr)
    assert del_clean.status_code == 200
    assert del_clean.json()["deleted"] is True


def test_staff_safe_retention_delete_with_sales_history(client, db, test_store):
    mgr = _make_user(db, "mgr_ret@s1.example", "mgr_ret", "Retention Manager", UserRole.MANAGER, store=test_store)
    cashier = _make_user(db, "cashier_ret@s1.example", "cashier_ret", "Retention Cashier", UserRole.STAFF, store=test_store)

    cat = Category(store_id=test_store.id, name="RetCat", slug="ret-cat", is_active=True)
    db.add(cat)
    db.flush()
    prod = Product(store_id=test_store.id, category_id=cat.id, name="RetItem", sku="RET-1", purchase_price=1.0, selling_price=2.0)
    db.add(prod)
    db.flush()
    sale = Sale(
        store_id=test_store.id,
        invoice_number="INV-RET-001",
        subtotal=2.0,
        tax_amount=0.16,
        total_amount=2.16,
        payment_method=PaymentMethod.CASH,
        payment_status=PaymentStatus.PAID,
        cashier_user_id=cashier.id,
    )
    db.add(sale)
    db.commit()

    hdr = _hdr(mgr, test_store)
    res = client.delete(f"/api/v1/users/{cashier.id}", headers=hdr)
    assert res.status_code == 200
    body = res.json()
    assert body["deleted"] is False
    assert body["archived"] is True
    assert body["is_active"] is False

    # Sale record remains safely attributed to cashier
    db.refresh(sale)
    assert sale.cashier_user_id == cashier.id


def test_platform_admin_global_stores_and_cross_store_user_management(client, db, test_store):
    plat = _make_user(db, "plat_global@test.com", "plat_global", "Global Platform", UserRole.PLATFORM_ADMIN, store=None)
    store_b = _make_store(db, "Branch Beta Market", "BRB-002", is_active=True)
    store_susp = _make_store(db, "Suspended Store", "SUS-003", is_active=False)
    mgr_s1 = _make_user(db, "mgr_s1@test.com", "mgr_s1", "Store1 Primary", UserRole.MANAGER, store=test_store)
    staff_s1 = _make_user(db, "staff_s1@test.com", "staff_s1", "Store1 Staff", UserRole.STAFF, store=test_store)
    db.commit()

    plat_hdr = _hdr(plat)

    # 1. Platform Admin views all stores and inspects store detail
    stores_res = client.get("/api/v1/platform/stores", headers=plat_hdr)
    assert stores_res.status_code == 200
    stores_list = stores_res.json()
    assert len(stores_list) >= 2
    s1_row = next(s for s in stores_list if s["id"] == test_store.id)
    assert s1_row["owner_name"] == "Store1 Primary"

    detail_res = client.get(f"/api/v1/platform/stores/{test_store.id}", headers=plat_hdr)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["managers"]) == 1
    assert len(detail["staff"]) == 1

    # 2. Platform Admin creates Manager for store_b via invitation (and cannot create PLATFORM_ADMIN)
    assert client.post("/api/v1/platform/users", json={
        "email": "rogue_root@test.com",
        "username": "rogue_root",
        "full_name": "Rogue Root",
        "role": "platform_admin",
        "store_id": store_b.id,
    }, headers=plat_hdr).status_code == 403

    create_mgr_b = client.post("/api/v1/platform/users", json={
        "email": "mgr_b@test.com",
        "username": "mgr_b",
        "full_name": "Branch Beta Manager",
        "role": "manager",
        "store_id": store_b.id,
    }, headers=plat_hdr)
    assert create_mgr_b.status_code == 201, create_mgr_b.text
    mgr_b_id = create_mgr_b.json()["id"]
    token_b = parse_qs(urlparse(create_mgr_b.json()["activation_url"]).query)["token"][0]
    assert client.post("/api/v1/invitations/activate", json={"token": token_b, "password": "BetaMgr123!"}).status_code == 200

    # 3. Sole Manager protection: cannot demote mgr_s1 while staff_s1 depends on test_store
    demote_sole = client.put(f"/api/v1/platform/users/{mgr_s1.id}", json={"role": "staff"}, headers=plat_hdr)
    assert demote_sole.status_code == 400

    # 4. Platform Admin promotes staff_s1 -> MANAGER, then demoting mgr_s1 -> STAFF succeeds!
    assert client.put(f"/api/v1/platform/users/{staff_s1.id}", json={"role": "manager"}, headers=plat_hdr).status_code == 200
    assert client.put(f"/api/v1/platform/users/{mgr_s1.id}", json={"role": "staff"}, headers=plat_hdr).status_code == 200

    # 5. Reassign mgr_s1 (now STAFF) from test_store -> store_b cleanly, rejecting suspended/invalid store
    assert client.put(f"/api/v1/platform/users/{mgr_s1.id}", json={"store_id": store_susp.id}, headers=plat_hdr).status_code == 400
    assert client.put(f"/api/v1/platform/users/{mgr_s1.id}", json={"store_id": 999999}, headers=plat_hdr).status_code == 404
    re_res = client.put(f"/api/v1/platform/users/{mgr_s1.id}", json={"store_id": store_b.id}, headers=plat_hdr)
    assert re_res.status_code == 200
    assert [s["id"] for s in re_res.json()["stores"]] == [store_b.id]

    # Reassigned user loses access to test_store and gains access to store_b
    re_hdr_old = _hdr(db.query(User).filter(User.id == mgr_s1.id).first(), test_store)
    re_hdr_new = _hdr(db.query(User).filter(User.id == mgr_s1.id).first(), store_b)
    assert client.get("/api/v1/products", headers=re_hdr_old).status_code == 403
    assert client.get("/api/v1/products", headers=re_hdr_new).status_code == 200

    # 6. Platform Admin cannot modify its own PLATFORM_ADMIN account via /platform/users/{id}
    assert client.put(f"/api/v1/platform/users/{plat.id}", json={"full_name": "Self Mod"}, headers=plat_hdr).status_code == 403
    assert client.delete(f"/api/v1/platform/users/{plat.id}", headers=plat_hdr).status_code == 400

    # 7. Platform Admin can deactivate & safely delete Staff account
    assert client.put(f"/api/v1/platform/users/{mgr_s1.id}/status?is_active=false", headers=plat_hdr).status_code == 200
    del_s1 = client.delete(f"/api/v1/platform/users/{mgr_s1.id}", headers=plat_hdr)
    assert del_s1.status_code == 200
    assert del_s1.json()["deleted"] is True

    # Verify mgr_b still active in store_b
    assert client.post("/api/v1/auth/manager-login", json={"username_or_email": "mgr_b", "password": "BetaMgr123!"}).status_code == 200

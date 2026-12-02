from app.core.security import get_password_hash
from app.models.auth import User, StoreMembership, UserRole


def _create_user_with_membership(db, store, email, username, password, full_name, role, attach_store=True, is_superuser=False):
    user = User(
        email=email,
        username=username,
        hashed_password=get_password_hash(password),
        full_name=full_name,
        role=role,
        is_active=True,
        is_superuser=is_superuser,
    )
    db.add(user)
    db.flush()
    if attach_store and store:
        db.add(StoreMembership(user_id=user.id, store_id=store.id, role=role, is_default=True))
    db.commit()
    db.refresh(user)
    return user


def test_three_portal_login_isolation(client, db, test_store):
    _create_user_with_membership(db, test_store, "staff1@test.com", "staff1", "secret123", "Staff One", UserRole.STAFF)
    _create_user_with_membership(db, test_store, "mgr1@test.com", "mgr1", "secret123", "Manager One", UserRole.MANAGER, is_superuser=True)
    _create_user_with_membership(db, None, "plat1@test.com", "plat1", "secret123", "Platform One", UserRole.PLATFORM_ADMIN, attach_store=False, is_superuser=True)
    _create_user_with_membership(db, None, "orphanstaff@test.com", "orphanstaff", "secret123", "Orphan Staff", UserRole.STAFF, attach_store=False)

    # 1. Staff can log in through /staff-login; Manager & Platform Admin rejected
    r = client.post("/api/v1/auth/staff-login", json={"username_or_email": "staff1@test.com", "password": "secret123"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "staff"
    assert client.post("/api/v1/auth/staff-login", json={"username_or_email": "mgr1@test.com", "password": "secret123"}).status_code == 403
    assert client.post("/api/v1/auth/staff-login", json={"username_or_email": "plat1@test.com", "password": "secret123"}).status_code == 403

    # 2. Staff without active store membership cannot log in through /staff-login
    assert client.post("/api/v1/auth/staff-login", json={"username_or_email": "orphanstaff@test.com", "password": "secret123"}).status_code == 403

    # 3. Manager can log in through /manager-login; Staff & Platform Admin rejected
    r_mgr = client.post("/api/v1/auth/manager-login", json={"username_or_email": "mgr1@test.com", "password": "secret123"})
    assert r_mgr.status_code == 200
    assert r_mgr.json()["user"]["role"] == "manager"
    assert client.post("/api/v1/auth/manager-login", json={"username_or_email": "staff1@test.com", "password": "secret123"}).status_code == 403
    assert client.post("/api/v1/auth/manager-login", json={"username_or_email": "plat1@test.com", "password": "secret123"}).status_code == 403

    # 4. Platform Admin can log in through /platform-login; Staff & Manager rejected
    r_plat = client.post("/api/v1/auth/platform-login", json={"username_or_email": "plat1@test.com", "password": "secret123"})
    assert r_plat.status_code == 200
    assert r_plat.json()["user"]["role"] == "platform_admin"
    assert client.post("/api/v1/auth/platform-login", json={"username_or_email": "staff1@test.com", "password": "secret123"}).status_code == 403
    assert client.post("/api/v1/auth/platform-login", json={"username_or_email": "mgr1@test.com", "password": "secret123"}).status_code == 403

    # 5. Legacy /admin-login portal removed
    assert client.post("/api/v1/auth/admin-login", json={"username_or_email": "mgr1@test.com", "password": "secret123"}).status_code == 404


def test_api_rbac_isolation_across_portals(client, db, test_store):
    _create_user_with_membership(db, test_store, "staff2@test.com", "staff2", "secret123", "Staff Two", UserRole.STAFF)
    _create_user_with_membership(db, test_store, "mgr2@test.com", "mgr2", "secret123", "Manager Two", UserRole.MANAGER, is_superuser=True)
    _create_user_with_membership(db, None, "plat2@test.com", "plat2", "secret123", "Platform Two", UserRole.PLATFORM_ADMIN, attach_store=False, is_superuser=True)

    staff_tok = client.post("/api/v1/auth/staff-login", json={"username_or_email": "staff2@test.com", "password": "secret123"}).json()["access_token"]
    mgr_tok = client.post("/api/v1/auth/manager-login", json={"username_or_email": "mgr2@test.com", "password": "secret123"}).json()["access_token"]
    plat_tok = client.post("/api/v1/auth/platform-login", json={"username_or_email": "plat2@test.com", "password": "secret123"}).json()["access_token"]

    staff_hdr = {"Authorization": f"Bearer {staff_tok}", "X-Store-Id": str(test_store.id)}
    mgr_hdr = {"Authorization": f"Bearer {mgr_tok}", "X-Store-Id": str(test_store.id)}
    plat_hdr = {"Authorization": f"Bearer {plat_tok}"}

    # Staff allowed endpoints
    assert client.get("/api/v1/dashboard/staff-summary", headers=staff_hdr).status_code == 200
    assert client.get("/api/v1/products", headers=staff_hdr).status_code == 200
    assert client.get("/api/v1/inventory/summary", headers=staff_hdr).status_code == 200

    # Staff rejected from Manager & Platform endpoints
    assert client.get("/api/v1/dashboard/metrics", headers=staff_hdr).status_code == 403
    assert client.get("/api/v1/purchases/orders", headers=staff_hdr).status_code == 403
    assert client.get("/api/v1/suppliers", headers=staff_hdr).status_code == 403
    assert client.get("/api/v1/ai/reorder-recommendations", headers=staff_hdr).status_code == 403
    assert client.get("/api/v1/users", headers=staff_hdr).status_code == 403
    assert client.get("/api/v1/auth/manager/overview", headers=staff_hdr).status_code == 403
    assert client.get("/api/v1/platform/users", headers=staff_hdr).status_code == 403

    # Manager allowed endpoints
    assert client.get("/api/v1/dashboard/metrics", headers=mgr_hdr).status_code == 200
    assert client.get("/api/v1/purchases/orders", headers=mgr_hdr).status_code == 200
    assert client.get("/api/v1/suppliers", headers=mgr_hdr).status_code == 200
    assert client.get("/api/v1/ai/reorder-recommendations", headers=mgr_hdr).status_code == 200
    assert client.get("/api/v1/auth/manager/overview", headers=mgr_hdr).status_code == 200
    assert client.get("/api/v1/auth/manager/audit-logs", headers=mgr_hdr).status_code == 200
    assert client.get("/api/v1/users", headers=mgr_hdr).status_code == 200

    # Manager rejected from Platform endpoints even if is_superuser=True
    assert client.get("/api/v1/platform/dashboard", headers=mgr_hdr).status_code == 403
    assert client.get("/api/v1/platform/stores", headers=mgr_hdr).status_code == 403
    assert client.get("/api/v1/platform/users", headers=mgr_hdr).status_code == 403
    assert client.post("/api/v1/auth/stores", json={"name": "Rogue Store"}, headers=mgr_hdr).status_code == 403

    # Platform Admin cannot access store ledger directly (403)
    assert client.get("/api/v1/products", headers=plat_hdr).status_code == 403
    assert client.get("/api/v1/platform/stores", headers=plat_hdr).status_code == 200

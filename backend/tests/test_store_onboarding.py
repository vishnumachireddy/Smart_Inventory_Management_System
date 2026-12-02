from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, parse_qs
from app.core.security import get_password_hash, create_access_token
from app.models.auth import User, Store, StoreMembership, UserRole, AccountInvitation, OnboardingStatus
from app.models.catalog import Category, Product


def _make_platform_admin(db):
    user = db.query(User).filter(User.email == "root_platform@stocksense.com").first()
    if not user:
        user = User(
            email="root_platform@stocksense.com",
            username="root_platform",
            hashed_password=get_password_hash("platform123"),
            full_name="Platform Root Admin",
            role=UserRole.PLATFORM_ADMIN,
            is_active=True,
            is_superuser=True,
            requires_password_setup=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def test_full_onboarding_approval_activation_and_isolation(client, db, test_store, admin_headers):
    platform_admin = _make_platform_admin(db)

    # 1. Public applicant submits a Store Onboarding Application
    apply_payload = {
        "store_name": "Evergreen Fresh Market",
        "business_type": "Supermarket / Hypermarket",
        "address": "450 Market Street",
        "city": "Austin",
        "state": "TX",
        "country": "United States",
        "business_email": "ops@evergreen.example",
        "business_phone": "+1-512-555-0100",
        "owner_full_name": "Elena Rostova",
        "contact_email": "elena@evergreen.example",
        "contact_phone": "+1-512-555-0101",
        "preferred_username": "elena_owner",
        "additional_info": "2 retail registers, 1200 SKUs",
    }
    apply_res = client.post("/api/v1/onboarding/apply", json=apply_payload)
    assert apply_res.status_code == 201, apply_res.text
    apply_data = apply_res.json()

    # 2. Applicant is NOT automatically logged in and no Store/User was created yet
    assert "access_token" not in apply_data
    assert apply_data["status"] == "PENDING"
    assert apply_data["reference_code"].startswith("APP-")
    assert db.query(Store).filter(Store.name == "Evergreen Fresh Market").first() is None
    assert db.query(User).filter(User.email == "elena@evergreen.example").first() is None

    # 5. Pending applicant cannot log in as Manager
    pending_login = client.post("/api/v1/auth/manager-login", json={
        "username_or_email": "elena@evergreen.example",
        "password": "anypassword123"
    })
    assert pending_login.status_code == 401

    # 4. Store Manager cannot access Platform Admin endpoints or log into Platform portal
    assert client.get("/api/v1/platform/dashboard", headers=admin_headers).status_code == 403
    assert client.get("/api/v1/platform/applications", headers=admin_headers).status_code == 403
    assert client.post("/api/v1/auth/platform-login", json={
        "username_or_email": "testmanager@stocksense.com",
        "password": "password123"
    }).status_code == 403

    # Platform Admin logs in via /platform-login
    plat_login = client.post("/api/v1/auth/platform-login", json={
        "username_or_email": "root_platform@stocksense.com",
        "password": "platform123"
    })
    assert plat_login.status_code == 200, plat_login.text
    plat_headers = {"Authorization": f"Bearer {plat_login.json()['access_token']}"}

    # 3. Application appears in Platform Admin dashboard and list
    dash_res = client.get("/api/v1/platform/dashboard", headers=plat_headers)
    assert dash_res.status_code == 200
    assert dash_res.json()["pending_applications"] >= 1

    apps_res = client.get("/api/v1/platform/applications", headers=plat_headers)
    assert apps_res.status_code == 200
    matching = [a for a in apps_res.json() if a["reference_code"] == apply_data["reference_code"]]
    assert len(matching) == 1
    app_id = matching[0]["id"]

    # Test status transitions: PENDING -> UNDER_REVIEW -> INFORMATION_REQUESTED
    assert client.post(f"/api/v1/platform/applications/{app_id}/review", headers=plat_headers).status_code == 200
    assert client.post(
        f"/api/v1/platform/applications/{app_id}/request-info",
        json={"notes": "Please upload business registration ID"},
        headers=plat_headers,
    ).status_code == 200

    # 4b. Store Admin still cannot approve an application
    assert client.post(f"/api/v1/platform/applications/{app_id}/approve", headers=admin_headers).status_code == 403

    # 6 & 7. Platform Admin approves application -> creates new isolated Store & inactive Admin + invitation
    approve_res = client.post(f"/api/v1/platform/applications/{app_id}/approve", headers=plat_headers)
    assert approve_res.status_code == 200, approve_res.text
    app_out = approve_res.json()
    new_store_id = app_out["store_id"]
    assert new_store_id != test_store.id
    assert app_out["store_code"] != test_store.code
    assert app_out["application"]["status"] == "APPROVED"

    # Repeated approval must fail
    assert client.post(f"/api/v1/platform/applications/{app_id}/approve", headers=plat_headers).status_code == 400

    # Parse single-use raw token from activation_url
    parsed_qs = parse_qs(urlparse(app_out["activation_url"]).query)
    raw_token = parsed_qs["token"][0]

    # Verify token works
    verify_res = client.get(f"/api/v1/invitations/verify?token={raw_token}")
    assert verify_res.status_code == 200
    assert verify_res.json()["email"] == "elena@evergreen.example"

    # 8. Approved applicant activates account and sets password (becomes MANAGER)
    act_res = client.post("/api/v1/invitations/activate", json={
        "token": raw_token,
        "password": "ElenaStrongPassword123!"
    })
    assert act_res.status_code == 200, act_res.text
    assert act_res.json()["role"] == "manager"
    assert act_res.json()["login_portal"] == "/manager/login"

    # 12. Reusing the same invitation token must fail
    reuse_res = client.post("/api/v1/invitations/activate", json={
        "token": raw_token,
        "password": "AnotherPassword123!"
    })
    assert reuse_res.status_code == 400

    # 9. Newly activated Store Manager can log in via /manager-login
    elena_login = client.post("/api/v1/auth/manager-login", json={
        "username_or_email": "elena@evergreen.example",
        "password": "ElenaStrongPassword123!"
    })
    assert elena_login.status_code == 200, elena_login.text
    elena_hdr = {
        "Authorization": f"Bearer {elena_login.json()['access_token']}",
        "X-Store-Id": str(new_store_id),
    }

    # 10. Two different stores cannot access each other's inventory/data
    # Store 1 Admin creates a product in test_store
    cat1 = client.post("/api/v1/categories", json={"name": "Store 1 Dairy"}, headers=admin_headers)
    assert cat1.status_code == 201
    prod1 = client.post("/api/v1/products", json={
        "name": "Store 1 Exclusive Milk",
        "category_id": cat1.json()["id"],
        "sku": "S1-MILK-001",
        "purchase_price": 2.0,
        "selling_price": 4.0,
        "initial_stock": 25,
    }, headers=admin_headers)
    assert prod1.status_code == 201

    # Store 2 Admin (Elena) cannot see Store 1's products
    elena_prods = client.get("/api/v1/products", headers=elena_hdr)
    assert elena_prods.status_code == 200
    assert all(p["sku"] != "S1-MILK-001" for p in elena_prods.json())

    # Store 2 Admin tampering with X-Store-Id to test_store (Store 1) is rejected with 403
    tamper_hdr = {
        "Authorization": f"Bearer {elena_login.json()['access_token']}",
        "X-Store-Id": str(test_store.id),
    }
    assert client.get("/api/v1/products", headers=tamper_hdr).status_code == 403
    assert client.get("/api/v1/inventory/summary", headers=tamper_hdr).status_code == 403
    assert client.put(f"/api/v1/auth/stores/{test_store.id}", json={"name": "Hijacked"}, headers=elena_hdr).status_code == 403

    # 11. Store Manager cannot create a Manager or Platform Admin
    plat_create_attempt = client.post("/api/v1/users", json={
        "email": "rogue_plat@evergreen.example",
        "username": "rogue_plat",
        "full_name": "Rogue Platform",
        "role": "platform_admin",
    }, headers=elena_hdr)
    assert plat_create_attempt.status_code == 403

    # Store Manager invites a Staff member via secure invitation link
    invite_staff = client.post("/api/v1/users", json={
        "email": "cashier_elena@evergreen.example",
        "username": "cashier_elena",
        "full_name": "Cashier Sam",
        "role": "staff",
        "send_invite": True,
    }, headers=elena_hdr)
    assert invite_staff.status_code == 201, invite_staff.text
    assert invite_staff.json()["requires_password_setup"] is True
    staff_token = parse_qs(urlparse(invite_staff.json()["activation_url"]).query)["token"][0]

    # Staff cannot log in before activation (fails 401 with placeholder pw or 403/401)
    assert client.post("/api/v1/auth/staff-login", json={
        "username_or_email": "cashier_elena@evergreen.example",
        "password": "anything123"
    }).status_code == 401

    # Activate Staff and log in via /staff-login
    assert client.post("/api/v1/invitations/activate", json={
        "token": staff_token,
        "password": "StaffPassword123!"
    }).status_code == 200
    assert client.post("/api/v1/auth/staff-login", json={
        "username_or_email": "cashier_elena@evergreen.example",
        "password": "StaffPassword123!"
    }).status_code == 200


def test_expired_invitation_and_rejection_flow(client, db):
    platform_admin = _make_platform_admin(db)
    plat_tok = create_access_token(subject=platform_admin.id, claims={"role": "platform_admin", "email": platform_admin.email})
    plat_hdr = {"Authorization": f"Bearer {plat_tok}"}

    # Submit second application to test Rejection & Expiration
    res = client.post("/api/v1/onboarding/apply", json={
        "store_name": "Declined Mart",
        "business_type": "Grocery & Fresh Produce",
        "address": "99 Test Lane",
        "city": "Dallas",
        "state": "TX",
        "country": "United States",
        "business_email": "ops@declined.example",
        "business_phone": "+1-555-0200",
        "owner_full_name": "Test Owner",
        "contact_email": "owner@declined.example",
        "contact_phone": "+1-555-0201",
        "preferred_username": "declined_owner",
    })
    assert res.status_code == 201
    ref_code = res.json()["reference_code"]
    apps = client.get(f"/api/v1/platform/applications?search={ref_code}", headers=plat_hdr).json()
    app_id = apps[0]["id"]

    # Reject application
    rej = client.post(f"/api/v1/platform/applications/{app_id}/reject", json={"reason": "Incomplete tax ID"}, headers=plat_hdr)
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    # Cannot approve after rejection
    assert client.post(f"/api/v1/platform/applications/{app_id}/approve", headers=plat_hdr).status_code == 400

    # Test expired invitation token directly
    inv_user = User(
        email="expired_invite@test.com",
        username="expired_invite",
        hashed_password=get_password_hash("placeholder"),
        full_name="Expired Invite User",
        role=UserRole.STAFF,
        is_active=False,
        requires_password_setup=True,
    )
    db.add(inv_user)
    db.flush()
    import hashlib
    raw_exp_token = "expired_raw_token_1234567890abcdef"
    exp_inv = AccountInvitation(
        user_id=inv_user.id,
        email=inv_user.email,
        token_hash=hashlib.sha256(raw_exp_token.encode()).hexdigest(),
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    db.add(exp_inv)
    db.commit()

    assert client.get(f"/api/v1/invitations/verify?token={raw_exp_token}").status_code == 400
    assert client.post("/api/v1/invitations/activate", json={
        "token": raw_exp_token,
        "password": "NewPassword123!"
    }).status_code == 400

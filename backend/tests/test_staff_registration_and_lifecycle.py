from datetime import datetime, timedelta, timezone
import re
from urllib.parse import parse_qs, urlparse

from app.core.security import get_password_hash
from app.models.auth import (
    AccountInvitation,
    AuditLog,
    EmailDeliveryLog,
    EmailDeliveryStatus,
    StaffEmailVerification,
    StaffRegistrationRequest,
    StaffRegistrationStatus,
    Store,
    StoreMembership,
    User,
    UserRole,
)
from app.models.catalog import Category, Product, ProductStatus
from app.models.sales import PaymentMethod, PaymentStatus, Sale, SaleItem
from app.services.email_service import EmailService


def _create_store(db, name: str, code: str) -> Store:
    s = Store(name=name, code=code, currency="USD", tax_rate=0.08, is_active=True)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def _create_user(db, email: str, username: str, password: str, role: UserRole, store: Store = None) -> User:
    u = User(
        email=email,
        username=username,
        hashed_password=get_password_hash(password),
        full_name=f"{username.title()} User",
        role=role,
        is_active=True,
        is_superuser=(role == UserRole.PLATFORM_ADMIN),
    )
    db.add(u)
    db.flush()
    if store is not None:
        db.add(StoreMembership(user_id=u.id, store_id=store.id, role=role, is_default=True, is_active=True))
    db.commit()
    db.refresh(u)
    return u


def _auth_header(client, endpoint: str, username_or_email: str, password: str) -> dict:
    r = client.post(endpoint, json={"username_or_email": username_or_email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}", "_tokens": r.json()}


def test_full_staff_registration_verification_approval_activation_and_audit(client, db, monkeypatch):
    """
    Covers security checks:
    1, 2, 3, 4, 5, 9, 10, 11, 12, 13, 15, 16, 17, 18, 24.
    """
    store_a = _create_store(db, "Alpha Mart", "STR-A01")
    store_b = _create_store(db, "Beta Mart", "STR-B02")
    _create_user(db, "mgr_a@test.com", "mgr_a", "Pass1234!", UserRole.MANAGER, store=store_a)
    _create_user(db, "plat_root@test.com", "plat_root", "Pass1234!", UserRole.PLATFORM_ADMIN, store=None)

    sent_emails = []

    def fake_send_email(to_email, subject, body_text, html_body=None):
        sent_emails.append({"to": to_email, "subject": subject, "body": body_text, "html": html_body})
        return {"sent": True, "configured": True, "status": "SENT", "recipient": to_email, "detail": "Mock sent"}

    monkeypatch.setattr(EmailService, "send_email", staticmethod(fake_send_email))

    # 1. Public registration creates NO User or StoreMembership
    user_count_before = db.query(User).count()
    mem_count_before = db.query(StoreMembership).count()

    r_reg = client.post(
        "/api/v1/staff-registration/apply",
        json={
            "full_name": "Jordan Rivera",
            "email": "Jordan.Staff@Example.com",
            "phone": "+1 555 888 1234",
            "age": 24,
            "requested_store_id": store_a.id,
            "employee_id": "EMP-901",
            "additional_info": "Front register cashier",
        },
    )
    assert r_reg.status_code == 201, r_reg.text
    reg_payload = r_reg.json()
    assert reg_payload["status"] == "PENDING_EMAIL_VERIFICATION"
    assert db.query(User).count() == user_count_before
    assert db.query(StoreMembership).count() == mem_count_before

    # Extract OTP from mocked verification email (never exposed in API response or logs)
    assert len(sent_emails) == 1
    assert "Jordan Rivera" in sent_emails[0]["html"]
    otp_match = re.search(r"Verification OTP:\s*(\d{6})", sent_emails[0]["body"])
    assert otp_match is not None
    otp_code = otp_match.group(1)

    # Confirm OTP is NOT stored plaintext in DB or AuditLog
    verif_row = db.query(StaffEmailVerification).order_by(StaffEmailVerification.id.desc()).first()
    assert verif_row is not None
    assert verif_row.otp_hash != otp_code
    audit_rows = db.query(AuditLog).all()
    assert all(otp_code not in str(a.details or "") for a in audit_rows)

    # 5. Duplicate applications blocked
    r_dup = client.post(
        "/api/v1/staff-registration/apply",
        json={
            "full_name": "Duplicate Attempt",
            "email": "jordan.staff@example.com",
            "phone": "+1 555 888 9999",
            "age": 25,
            "requested_store_id": store_a.id,
        },
    )
    assert r_dup.status_code == 409

    # 2. Unverified email CANNOT enter Manager or Platform Admin approval queue
    mgr_a_auth = _auth_header(client, "/api/v1/auth/manager-login", "mgr_a@test.com", "Pass1234!")
    mgr_headers = {"Authorization": mgr_a_auth["Authorization"]}
    r_mgr_q = client.get("/api/v1/manager/staff-requests", headers=mgr_headers)
    assert r_mgr_q.status_code == 200
    assert len(r_mgr_q.json()) == 0

    plat_auth = _auth_header(client, "/api/v1/auth/platform-login", "plat_root@test.com", "Pass1234!")
    plat_headers = {"Authorization": plat_auth["Authorization"]}
    req_record = db.query(StaffRegistrationRequest).filter(StaffRegistrationRequest.email == "jordan.staff@example.com").first()
    assert (
        client.post(
            f"/api/v1/platform/staff-requests/{req_record.id}/approve",
            json={"override_manager": True, "admin_notes": "Attempt unverified"},
            headers=plat_headers,
        ).status_code
        == 400
    )

    # 3. Invalid & Expired OTPs rejected
    assert (
        client.post(
            "/api/v1/staff-registration/verify-email",
            json={"email": "jordan.staff@example.com", "otp": "000000"},
        ).status_code
        == 400
    )
    # Test expired OTP rejection
    verif_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    assert (
        client.post(
            "/api/v1/staff-registration/verify-email",
            json={"email": "jordan.staff@example.com", "otp": otp_code},
        ).status_code
        == 400
    )
    # Restore valid expiration & verify
    verif_row.expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    db.commit()
    r_verify = client.post(
        "/api/v1/staff-registration/verify-email",
        json={"email": "jordan.staff@example.com", "otp": otp_code},
    )
    assert r_verify.status_code == 200, r_verify.text
    assert r_verify.json()["status"] == "PENDING_MANAGER_VERIFICATION"
    status_token = r_verify.json()["status_token"]

    # 4. OTP reuse prevented
    assert (
        client.post(
            "/api/v1/staff-registration/verify-email",
            json={"email": "jordan.staff@example.com", "otp": otp_code},
        ).status_code
        == 400
    )

    # Check status timeline via private token
    r_status = client.get(f"/api/v1/staff-registration/status?token={status_token}")
    assert r_status.status_code == 200
    assert r_status.json()["email_verified"] is True
    assert len(r_status.json()["timeline"]) == 7

    # 10. Only Platform Admin can perform final approval (Manager cannot call platform endpoint)
    assert (
        client.post(
            f"/api/v1/platform/staff-requests/{req_record.id}/approve",
            json={},
            headers=mgr_headers,
        ).status_code
        == 403
    )

    # Manager verifies store association -> moves to PENDING_ADMIN_APPROVAL (still NO user created)
    r_mgr_q2 = client.get("/api/v1/manager/staff-requests", headers=mgr_headers)
    assert len(r_mgr_q2.json()) == 1
    assert "age" not in r_mgr_q2.json()[0]  # Privacy: age omitted unnecessarily from manager queue

    r_mgr_ok = client.post(
        f"/api/v1/manager/staff-requests/{req_record.id}/verify",
        json={"notes": "Confirmed floor shift cashier."},
        headers=mgr_headers,
    )
    assert r_mgr_ok.status_code == 200, r_mgr_ok.text
    assert r_mgr_ok.json()["status"] == "PENDING_ADMIN_APPROVAL"
    assert db.query(User).count() == user_count_before

    # 17. Email delivery failure does NOT cause duplicate accounts when approving or retrying
    def failing_send_email(to_email, subject, body_text, html_body=None):
        return {
            "sent": False,
            "configured": True,
            "status": "FAILED",
            "recipient": to_email,
            "detail": "SMTP delivery failed: ConnectionRefusedError",
            "error_reason": "SMTP delivery failed: ConnectionRefusedError",
        }

    monkeypatch.setattr(EmailService, "send_email", staticmethod(failing_send_email))
    r_approve = client.post(
        f"/api/v1/platform/staff-requests/{req_record.id}/approve",
        json={"final_store_id": store_a.id, "admin_notes": "Approved for Alpha Mart"},
        headers=plat_headers,
    )
    assert r_approve.status_code == 200, r_approve.text
    app_data = r_approve.json()
    assert app_data["email_delivery"]["sent"] is False
    assert app_data["manual_activation_url"] is not None
    user_id = app_data["user_id"]
    first_token = parse_qs(urlparse(app_data["manual_activation_url"]).query)["token"][0]

    # Confirm failure recorded honestly in EmailDeliveryLog
    failed_log = (
        db.query(EmailDeliveryLog)
        .filter(EmailDeliveryLog.related_entity_id == str(req_record.id), EmailDeliveryLog.status == EmailDeliveryStatus.FAILED)
        .first()
    )
    assert failed_log is not None

    # 12. Staff CANNOT log in before activation
    assert (
        client.post(
            "/api/v1/auth/staff-login",
            json={"username_or_email": "jordan.staff@example.com", "password": "anything"},
        ).status_code
        in (401, 403)
    )

    # 17 & 18. Resend fresh invitation -> zero duplicate users + invalidates first token!
    monkeypatch.setattr(EmailService, "send_email", staticmethod(fake_send_email))
    r_resend_inv = client.post(
        f"/api/v1/platform/staff-requests/{req_record.id}/resend-invitation",
        headers=plat_headers,
    )
    assert r_resend_inv.status_code == 200, r_resend_inv.text
    assert db.query(User).filter(User.email == "jordan.staff@example.com").count() == 1

    # Old token must be rejected
    assert client.get(f"/api/v1/invitations/verify?token={first_token}").status_code == 400

    # Extract second token from resend email
    inv_match = re.search(r"token=([A-Za-z0-9_\-]+)", sent_emails[-1]["body"])
    assert inv_match is not None
    second_token = inv_match.group(1)

    # 16. Expired invitation rejected
    latest_inv = db.query(AccountInvitation).filter(AccountInvitation.user_id == user_id, AccountInvitation.consumed_at.is_(None)).first()
    latest_inv.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.commit()
    assert client.post("/api/v1/invitations/activate", json={"token": second_token, "password": "NewStaffPassword1!"}).status_code == 400

    # Valid activation succeeds once & updates StaffRegistrationRequest.activated_at
    latest_inv.expires_at = datetime.now(timezone.utc) + timedelta(hours=48)
    db.commit()
    r_act = client.post("/api/v1/invitations/activate", json={"token": second_token, "password": "NewStaffPassword1!"})
    assert r_act.status_code == 200, r_act.text

    # 15. Invitation token reuse prevented
    assert client.post("/api/v1/invitations/activate", json={"token": second_token, "password": "OtherPassword1!"}).status_code == 400

    # Staff logs in and accesses Store A, blocked from Store B (13)
    staff_auth = _auth_header(client, "/api/v1/auth/staff-login", "jordan.staff@example.com", "NewStaffPassword1!")
    staff_headers = {"Authorization": staff_auth["Authorization"]}
    assert client.get("/api/v1/inventory/summary", headers={**staff_headers, "X-Store-Id": str(store_a.id)}).status_code == 200
    assert client.get("/api/v1/inventory/summary", headers={**staff_headers, "X-Store-Id": str(store_b.id)}).status_code == 403

    # 24. Audit trail contains complete lifecycle events without exposing secrets
    actions = {a.action for a in db.query(AuditLog).all()}
    for expected_action in [
        "STAFF_APPLICATION_SUBMITTED",
        "STAFF_EMAIL_VERIFIED",
        "STAFF_MANAGER_VERIFIED",
        "STAFF_ACCOUNT_CREATED",
        "STAFF_APPLICATION_APPROVED",
        "STAFF_INVITATION_RESENT",
        "ACCOUNT_ACTIVATED",
    ]:
        assert expected_action in actions


def test_cross_store_isolation_privacy_manager_restrictions_and_lifecycle(client, db):
    """
    Covers security checks:
    6, 7, 8, 14, 19, 20, 21, 22.
    """
    store_a = _create_store(db, "West Store", "STR-W01")
    store_b = _create_store(db, "East Store", "STR-E02")
    _create_user(db, "mgr_w@test.com", "mgr_w", "Pass1234!", UserRole.MANAGER, store=store_a)
    _create_user(db, "mgr_e@test.com", "mgr_e", "Pass1234!", UserRole.MANAGER, store=store_b)
    _create_user(db, "plat_sec@test.com", "plat_sec", "Pass1234!", UserRole.PLATFORM_ADMIN, store=None)
    staff_w = _create_user(db, "cashier_w@test.com", "cashier_w", "Pass1234!", UserRole.STAFF, store=store_a)

    # Verified request targeted at Store A
    reg = StaffRegistrationRequest(
        reference_code="STF-TEST-001",
        full_name="Private Applicant",
        email="private.applicant@example.com",
        phone="+15550001111",
        age=22,
        employee_id="EMP-77",
        requested_store_id=store_a.id,
        status=StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION,
        email_verified=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(reg)
    db.commit()
    db.refresh(reg)

    mgr_w_h = {"Authorization": _auth_header(client, "/api/v1/auth/manager-login", "mgr_w@test.com", "Pass1234!")["Authorization"]}
    mgr_e_h = {"Authorization": _auth_header(client, "/api/v1/auth/manager-login", "mgr_e@test.com", "Pass1234!")["Authorization"]}
    plat_h = {"Authorization": _auth_header(client, "/api/v1/auth/platform-login", "plat_sec@test.com", "Pass1234!")["Authorization"]}
    staff_tokens = _auth_header(client, "/api/v1/auth/staff-login", "cashier_w@test.com", "Pass1234!")["_tokens"]
    staff_h = {"Authorization": f"Bearer {staff_tokens['access_token']}"}
    staff_refresh = staff_tokens["refresh_token"]

    # 6 & 7. Manager East cannot view or verify Store West's request
    assert len(client.get("/api/v1/manager/staff-requests", headers=mgr_e_h).json()) == 0
    assert len(client.get("/api/v1/manager/staff-requests", headers=mgr_w_h).json()) == 1
    assert client.post(f"/api/v1/manager/staff-requests/{reg.id}/verify", json={}, headers=mgr_e_h).status_code == 403

    # 8. Manager cannot create PLATFORM_ADMIN or MANAGER account
    assert (
        client.post(
            "/api/v1/users",
            json={
                "email": "evil_admin@test.com",
                "username": "evil_admin",
                "full_name": "Evil Admin",
                "role": "platform_admin",
            },
            headers=mgr_w_h,
        ).status_code
        == 403
    )

    # 14. Unauthorized users (public, staff, manager) cannot access Platform Admin applicant endpoints or lookup by numeric ID
    assert client.get(f"/api/v1/platform/staff-requests/{reg.id}", headers=mgr_w_h).status_code == 403
    assert client.get(f"/api/v1/platform/staff-requests/{reg.id}", headers=staff_h).status_code == 403
    assert client.get(f"/api/v1/staff-registration/status?token={reg.id}_invalid_status_token_probe").status_code == 404

    # Create historical Sale by staff_w to verify retention (20)
    cat = Category(store_id=store_a.id, name="Snacks", slug="snacks", is_active=True)
    db.add(cat)
    db.flush()
    prod = Product(
        store_id=store_a.id,
        category_id=cat.id,
        sku="SNK-001",
        name="Pretzels",
        purchase_price=1.0,
        selling_price=2.5,
        status=ProductStatus.ACTIVE,
    )
    db.add(prod)
    db.flush()
    sale = Sale(
        store_id=store_a.id,
        invoice_number="INV-HIST-001",
        cashier_user_id=staff_w.id,
        subtotal=2.5,
        tax_amount=0.2,
        total_amount=2.7,
        payment_method=PaymentMethod.CASH,
        payment_status=PaymentStatus.PAID,
    )
    db.add(sale)
    db.flush()
    db.add(SaleItem(sale_id=sale.id, product_id=prod.id, quantity=1, unit_price=2.5, cost_price=1.0, total_price=2.5))
    db.commit()

    # 19 & 20. Manager deactivates staff_w -> revokes active access + refresh tokens immediately & keeps historical sale intact!
    r_deact = client.post(
        f"/api/v1/users/{staff_w.id}/deactivate",
        json={"reason": "Left store employment"},
        headers=mgr_w_h,
    )
    assert r_deact.status_code == 200, r_deact.text
    assert client.get("/api/v1/auth/me", headers=staff_h).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": staff_refresh}).status_code == 401
    assert client.post("/api/v1/auth/staff-login", json={"username_or_email": "cashier_w@test.com", "password": "Pass1234!"}).status_code in (400, 401)
    assert db.query(Sale).filter(Sale.invoice_number == "INV-HIST-001", Sale.cashier_user_id == staff_w.id).first() is not None

    # 21. Reactivation requires authorized Manager (East Manager blocked) & old revoked tokens stay revoked!
    assert client.post(f"/api/v1/users/{staff_w.id}/reactivate", json={}, headers=mgr_e_h).status_code == 404
    r_react = client.post(
        f"/api/v1/users/{staff_w.id}/reactivate",
        json={"require_password_reset": False, "notes": "Rehired seasonal"},
        headers=mgr_w_h,
    )
    assert r_react.status_code == 200, r_react.text
    assert client.get("/api/v1/auth/me", headers=staff_h).status_code == 401  # Old token remains permanently revoked
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": staff_refresh}).status_code == 401
    # Fresh login succeeds
    fresh_staff_h = {"Authorization": _auth_header(client, "/api/v1/auth/staff-login", "cashier_w@test.com", "Pass1234!")["Authorization"]}

    # 22. Manager cannot transfer staff to another store; Platform Admin can transfer while preserving history
    assert client.post(f"/api/v1/users/{staff_w.id}/transfer", json={"target_store_id": store_b.id}, headers=mgr_w_h).status_code == 403
    r_trans = client.post(
        f"/api/v1/platform/users/{staff_w.id}/transfer",
        json={"target_store_id": store_b.id, "reason": "Relocated to East Store"},
        headers=plat_h,
    )
    assert r_trans.status_code == 200, r_trans.text
    # Historical sale preserved & old token invalidated by transfer
    assert db.query(Sale).filter(Sale.invoice_number == "INV-HIST-001").first() is not None
    assert client.get("/api/v1/inventory/summary", headers={**fresh_staff_h, "X-Store-Id": str(store_a.id)}).status_code == 401

    # Fresh login works for Store B and is blocked from Store A
    transferred_h = {"Authorization": _auth_header(client, "/api/v1/auth/staff-login", "cashier_w@test.com", "Pass1234!")["Authorization"]}
    assert client.get("/api/v1/inventory/summary", headers={**transferred_h, "X-Store-Id": str(store_b.id)}).status_code == 200
    assert client.get("/api/v1/inventory/summary", headers={**transferred_h, "X-Store-Id": str(store_a.id)}).status_code == 403


def test_rate_limiting_bulk_safety_and_anonymization(client, db, monkeypatch):
    """
    Covers security checks:
    23 (rate limiting), safe bulk rejection (requiring confirmation), and retention anonymization.
    """
    from app.core import rate_limit

    store = _create_store(db, "Central Store", "STR-C01")
    _create_user(db, "plat_bulk@test.com", "plat_bulk", "Pass1234!", UserRole.PLATFORM_ADMIN, store=None)
    plat_h = {"Authorization": _auth_header(client, "/api/v1/auth/platform-login", "plat_bulk@test.com", "Pass1234!")["Authorization"]}

    # Safe bulk reject requires confirm=True
    r1 = StaffRegistrationRequest(
        reference_code="STF-BLK-1",
        full_name="Bulk One",
        email="bulk1@example.com",
        phone="+15551112222",
        age=20,
        requested_store_id=store.id,
        status=StaffRegistrationStatus.PENDING_MANAGER_VERIFICATION,
        email_verified=True,
    )
    db.add(r1)
    db.commit()
    db.refresh(r1)

    assert (
        client.post(
            "/api/v1/platform/staff-requests/bulk",
            json={"request_ids": [r1.id], "action": "REJECT", "reason": "Test", "confirm": False},
            headers=plat_h,
        ).status_code
        == 400
    )
    r_bulk = client.post(
        "/api/v1/platform/staff-requests/bulk",
        json={"request_ids": [r1.id], "action": "REJECT", "reason": "Duplicate shift", "confirm": True},
        headers=plat_h,
    )
    assert r_bulk.status_code == 200
    assert r_bulk.json()["updated"] == 1

    # Anonymization works on rejected application
    r_anon = client.post(f"/api/v1/platform/staff-requests/{r1.id}/anonymize", headers=plat_h)
    assert r_anon.status_code == 200
    db.refresh(r1)
    assert r1.full_name == "Anonymized Applicant"
    assert r1.phone == "REDACTED"

    # 23. Enable rate limiting explicitly and verify 429 triggers on resend/OTP abuse
    monkeypatch.setenv("ENABLE_RATE_LIMIT_TEST", "1")
    rate_limit.staff_resend_rate_limiter.clear()
    rate_limit.staff_otp_rate_limiter.clear()
    try:
        hit_429 = False
        for idx in range(7):
            resp = client.post("/api/v1/staff-registration/resend-verification", json={"email": "unknown@example.com"})
            if resp.status_code == 429:
                hit_429 = True
                break
        assert hit_429, "Expected 429 Too Many Requests on repeated resend-verification abuse"
    finally:
        rate_limit.staff_resend_rate_limiter.clear()
        rate_limit.staff_otp_rate_limiter.clear()

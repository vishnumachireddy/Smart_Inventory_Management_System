from datetime import datetime, timedelta, timezone
import re
from urllib.parse import parse_qs, urlparse

from app.core.security import get_password_hash
from app.models.auth import (
    AccountInvitation,
    AuditLog,
    EmailDeliveryLog,
    EmailDeliveryStatus,
    Store,
    StoreMembership,
    User,
    UserRole,
    Vacancy,
    VacancyApplication,
    VacancyApplicationStatus,
    VacancyStatus,
)
from app.services.email_service import EmailService


def _mk_store(db, name: str, code: str, address: str) -> Store:
    s = Store(name=name, code=code, address=address, currency="USD", tax_rate=0.08, is_active=True)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def _mk_user(db, email: str, username: str, password: str, role: UserRole, store: Store = None) -> User:
    u = User(
        email=email,
        username=username,
        hashed_password=get_password_hash(password),
        full_name=f"{username.title()} Name",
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


def _hdr(client, endpoint: str, email: str, password: str) -> dict:
    r = client.post(endpoint, json={"username_or_email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_complete_vacancy_recruitment_e2e_and_capacity(client, db, monkeypatch):
    """
    Covers E2E tests 1-19 and 22-23:
    create -> publish -> public discovery & filter exclusion -> apply w/ resume -> OTP verify ->
    store-scoped manager review -> shortlist (no opening used) -> accept w/ email fail & retry ->
    activation & login -> reject other candidate -> cross-store isolation -> RBAC checks.
    """
    store_a = _mk_store(db, "Metro North Market", "STR-MN1", "100 Main St, Boston, MA")
    store_b = _mk_store(db, "Harbor South Market", "STR-HS2", "200 Harbor Rd, Seattle, WA")
    _mk_user(db, "mgr_north@test.com", "mgr_north", "Pass1234!", UserRole.MANAGER, store=store_a)
    _mk_user(db, "mgr_south@test.com", "mgr_south", "Pass1234!", UserRole.MANAGER, store=store_b)
    _mk_user(db, "staff_existing@test.com", "staff_existing", "Pass1234!", UserRole.STAFF, store=store_a)
    _mk_user(db, "plat_rec@test.com", "plat_rec", "Pass1234!", UserRole.PLATFORM_ADMIN, store=None)

    mgr_a_h = _hdr(client, "/api/v1/auth/manager-login", "mgr_north@test.com", "Pass1234!")
    mgr_b_h = _hdr(client, "/api/v1/auth/manager-login", "mgr_south@test.com", "Pass1234!")
    staff_h = _hdr(client, "/api/v1/auth/staff-login", "staff_existing@test.com", "Pass1234!")
    plat_h = _hdr(client, "/api/v1/auth/platform-login", "plat_rec@test.com", "Pass1234!")

    sent_emails = []

    def mock_send(to_email, subject, body_text, html_body=None):
        sent_emails.append({"to": to_email, "subject": subject, "body": body_text, "html": html_body})
        return {"sent": True, "configured": True, "status": "SENT", "recipient": to_email, "detail": "Mock sent"}

    monkeypatch.setattr(EmailService, "send_email", staticmethod(mock_send))

    # Staff cannot create vacancies or access manager recruitment routes
    future_dl = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    assert (
        client.post(
            "/api/v1/manager/vacancies",
            json={
                "job_title": "Cashier",
                "openings_total": 1,
                "job_description": "Handle checkout register cleanly.",
                "responsibilities": "Scan groceries",
                "required_skills": "POS accuracy",
                "employment_type": "Full-time",
                "application_deadline": future_dl,
            },
            headers=staff_h,
        ).status_code
        == 403
    )

    # 1. Manager creates vacancy as DRAFT (not visible publicly yet) + EXPIRED/PAUSED tests
    r_vac = client.post(
        "/api/v1/manager/vacancies",
        json={
            "job_title": "POS Register Specialist",
            "openings_total": 2,
            "job_description": "Operate front-end POS lanes and assist customers with FEFO goods.",
            "responsibilities": "Checkout billing, bagging, shelf price checks",
            "required_skills": "POS operation, communication",
            "employment_type": "Full-time",
            "application_deadline": future_dl,
            "min_age": 18,
            "working_hours": "9am - 5pm",
            "salary_range": "$18/hr",
            "publish_immediately": False,
        },
        headers=mgr_a_h,
    )
    assert r_vac.status_code == 201, r_vac.text
    vac_id = r_vac.json()["id"]
    assert r_vac.json()["status"] == "DRAFT"

    # 4. Draft vacancy must NOT appear in public vacancies or detail
    assert len(client.get("/api/v1/vacancies").json()["items"]) == 0
    assert client.get(f"/api/v1/vacancies/{vac_id}").status_code == 404

    # 2 & 3. Manager publishes -> appears publicly with store details and zero manager PII
    r_pub = client.patch(f"/api/v1/manager/vacancies/{vac_id}/status", json={"action": "publish"}, headers=mgr_a_h)
    assert r_pub.status_code == 200
    assert r_pub.json()["status"] == "PUBLISHED"

    r_list = client.get("/api/v1/vacancies")
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 1
    assert r_list.json()["items"][0]["store_name"] == "Metro North Market"
    assert "mgr_north@test.com" not in str(r_list.json())

    # Pause excludes publicly, resume restores
    assert client.patch(f"/api/v1/manager/vacancies/{vac_id}/status", json={"action": "pause"}, headers=mgr_a_h).status_code == 200
    assert client.get("/api/v1/vacancies").json()["total"] == 0
    assert client.patch(f"/api/v1/manager/vacancies/{vac_id}/status", json={"action": "resume"}, headers=mgr_a_h).status_code == 200
    assert client.get("/api/v1/vacancies").json()["total"] == 1

    # 5. Applicant 1 applies with multipart resume (creates NO User or StoreMembership)
    users_before = db.query(User).count()
    r_apply1 = client.post(
        f"/api/v1/vacancies/{vac_id}/apply",
        data={
            "full_name": "Elena Vance",
            "email": "elena.candidate@example.com",
            "phone": "+1 555 222 3333",
            "age": "24",
            "skills": "POS, FEFO",
            "previous_experience": "2 years supermarket",
        },
        files={"resume": ("elena_cv.pdf", b"%PDF-1.4 fake test pdf content", "application/pdf")},
    )
    assert r_apply1.status_code == 201, r_apply1.text
    assert r_apply1.json()["status"] == "PENDING_EMAIL_VERIFICATION"
    assert db.query(User).count() == users_before
    status_token_1 = r_apply1.json()["status_token"]

    # 19. Duplicate application to same vacancy blocked
    assert (
        client.post(
            f"/api/v1/vacancies/{vac_id}/apply",
            json={
                "full_name": "Elena Vance",
                "email": "elena.candidate@example.com",
                "phone": "+1 555 222 3333",
                "age": 24,
            },
        ).status_code
        == 409
    )

    # Unverified application must NOT appear in Manager A's queue
    assert client.get("/api/v1/manager/applications", headers=mgr_a_h).json()["summary"]["total"] == 0

    # 6. Extract OTP and verify email -> enters Manager A queue
    otp1 = re.search(r"Verification OTP:\s*(\d{6})", sent_emails[-1]["body"]).group(1)
    r_ver1 = client.post(
        "/api/v1/vacancy-applications/verify-email",
        json={"email": "elena.candidate@example.com", "otp": otp1},
    )
    assert r_ver1.status_code == 200, r_ver1.text
    assert r_ver1.json()["status"] == "SUBMITTED"
    status_token_1 = r_ver1.json()["status_token"]

    # OTP reuse blocked
    assert (
        client.post(
            "/api/v1/vacancy-applications/verify-email",
            json={"email": "elena.candidate@example.com", "otp": otp1},
        ).status_code
        == 400
    )

    # 7 & 8. Appears in Manager A, hidden from Manager B (plus resume download blocked for Manager B & Staff!)
    mgr_a_apps = client.get("/api/v1/manager/applications", headers=mgr_a_h).json()
    assert mgr_a_apps["summary"]["total"] == 1
    app1_id = mgr_a_apps["items"][0]["id"]
    assert client.get("/api/v1/manager/applications", headers=mgr_b_h).json()["summary"]["total"] == 0
    assert client.get(f"/api/v1/manager/applications/{app1_id}", headers=mgr_b_h).status_code == 403
    assert client.get(f"/api/v1/recruitment/resumes/{app1_id}", headers=mgr_b_h).status_code == 403
    assert client.get(f"/api/v1/recruitment/resumes/{app1_id}", headers=staff_h).status_code == 403
    assert client.get(f"/api/v1/recruitment/resumes/{app1_id}", headers=mgr_a_h).status_code == 200

    # 9. Manager shortlists Elena (does NOT consume vacancy opening)
    r_short = client.patch(
        f"/api/v1/manager/applications/{app1_id}/shortlist",
        json={"manager_notes": "Strong register background"},
        headers=mgr_a_h,
    )
    assert r_short.status_code == 200
    assert r_short.json()["status"] == "SHORTLISTED"
    assert client.get(f"/api/v1/manager/vacancies/{vac_id}", headers=mgr_a_h).json()["openings_remaining"] == 2

    # Manager B cannot accept Manager A's candidate
    assert client.post(f"/api/v1/manager/applications/{app1_id}/accept", json={}, headers=mgr_b_h).status_code == 403

    # 10, 11, 12, 22. Accept Elena while SMTP fails -> account & StoreMembership created, opening drops 2 -> 1, manual fallback given, resend invalidates first token without duplicating user
    def fail_send(to_email, subject, body_text, html_body=None):
        return {"sent": False, "configured": True, "status": "FAILED", "recipient": to_email, "detail": "SMTP error", "error_reason": "SMTPTimeout"}

    monkeypatch.setattr(EmailService, "send_email", staticmethod(fail_send))
    r_acc1 = client.post(
        f"/api/v1/manager/applications/{app1_id}/accept",
        json={"manager_notes": "Hired for register 1"},
        headers=mgr_a_h,
    )
    assert r_acc1.status_code == 200, r_acc1.text
    acc1_data = r_acc1.json()
    assert acc1_data["vacancy_openings_remaining"] == 1
    assert acc1_data["email_delivery"]["sent"] is False
    assert acc1_data["manual_activation_url"] is not None
    tok_old = parse_qs(urlparse(acc1_data["manual_activation_url"]).query)["token"][0]

    # Duplicate acceptance blocked (no second account, no double opening decrement)
    assert client.post(f"/api/v1/manager/applications/{app1_id}/accept", json={}, headers=mgr_a_h).status_code == 400

    # Retry resend via Manager A when SMTP recovers -> invalidates old token & preserves 1 User row
    monkeypatch.setattr(EmailService, "send_email", staticmethod(mock_send))
    assert client.post(f"/api/v1/manager/applications/{app1_id}/resend-invitation", headers=mgr_a_h).status_code == 200
    assert db.query(User).filter(User.email == "elena.candidate@example.com").count() == 1
    assert client.get(f"/api/v1/invitations/verify?token={tok_old}").status_code == 400

    tok_new = re.search(r"token=([A-Za-z0-9_\-]+)", sent_emails[-1]["body"]).group(1)

    # 14, 15, 16. Elena activates, logs in via /staff-login, sees Store A only
    r_act = client.post("/api/v1/invitations/activate", json={"token": tok_new, "password": "ElenaPassword99!"})
    assert r_act.status_code == 200, r_act.text
    # Cannot reuse activation token
    assert client.post("/api/v1/invitations/activate", json={"token": tok_new, "password": "OtherPassword99!"}).status_code == 400

    elena_h = _hdr(client, "/api/v1/auth/staff-login", "elena.candidate@example.com", "ElenaPassword99!")
    assert client.get("/api/v1/inventory/summary", headers={**elena_h, "X-Store-Id": str(store_a.id)}).status_code == 200
    assert client.get("/api/v1/inventory/summary", headers={**elena_h, "X-Store-Id": str(store_b.id)}).status_code == 403

    # Check 8-step status timeline shows ACCOUNT ACTIVATED
    r_st1 = client.get(f"/api/v1/vacancy-applications/status?token={status_token_1}")
    assert r_st1.status_code == 200
    assert len(r_st1.json()["timeline"]) == 8
    assert r_st1.json()["timeline"][-1]["completed"] is True

    # 17 & 18. Applicant 2 applies, verifies, gets rejected -> rejection keeps opening=1 & creates no account
    r_apply2 = client.post(
        f"/api/v1/vacancies/{vac_id}/apply",
        json={"full_name": "Marcus Cole", "email": "marcus@example.com", "phone": "+1 555 999 0000", "age": 29},
    )
    assert r_apply2.status_code == 201
    otp2 = re.search(r"Verification OTP:\s*(\d{6})", sent_emails[-1]["body"]).group(1)
    assert client.post("/api/v1/vacancy-applications/verify-email", json={"email": "marcus@example.com", "otp": otp2}).status_code == 200
    app2_id = db.query(VacancyApplication).filter(VacancyApplication.email == "marcus@example.com").first().id

    assert (
        client.post(
            f"/api/v1/manager/applications/{app2_id}/reject",
            json={"reason": "Unavailable for morning shifts"},
            headers=mgr_a_h,
        ).status_code
        == 200
    )
    assert db.query(User).filter(User.email == "marcus@example.com").first() is None
    assert client.get(f"/api/v1/manager/vacancies/{vac_id}", headers=mgr_a_h).json()["openings_remaining"] == 1

    # Platform Admin global recruitment overview visible
    assert client.get("/api/v1/platform/recruitment/overview", headers=plat_h).status_code == 200
    assert len(client.get("/api/v1/platform/recruitment/audit-logs", headers=plat_h).json()) >= 1


def test_concurrency_capacity_limit_expired_and_closed_rejection(client, db, monkeypatch):
    """
    Covers tests 20 & 21:
    1-opening vacancy accepts candidate A -> auto-closes -> rejects candidate B acceptance cleanly (409),
    and expired/closed vacancies reject new applications (400).
    """
    store = _mk_store(db, "Peak Retail", "STR-PR1", "50 Oak Ave")
    _mk_user(db, "mgr_peak@test.com", "mgr_peak", "Pass1234!", UserRole.MANAGER, store=store)
    mgr_h = _hdr(client, "/api/v1/auth/manager-login", "mgr_peak@test.com", "Pass1234!")

    sent = []
    monkeypatch.setattr(
        EmailService,
        "send_email",
        staticmethod(lambda to, sub, body, html_body=None: (sent.append(body), {"sent": True, "configured": True, "status": "SENT"})[1]),
    )

    dl = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    vac_id = client.post(
        "/api/v1/manager/vacancies",
        json={
            "job_title": "Single Slot Clerk",
            "openings_total": 1,
            "job_description": "Manage express lane and stock checks.",
            "responsibilities": "Billing and bagging",
            "required_skills": "Accuracy",
            "employment_type": "Part-time",
            "application_deadline": dl,
            "publish_immediately": True,
        },
        headers=mgr_h,
    ).json()["id"]

    # Two applicants apply & verify while open
    for idx, (cname, email) in enumerate([("Candidate Alpha", "cand_a@example.com"), ("Candidate Beta", "cand_b@example.com")]):
        r = client.post(
            f"/api/v1/vacancies/{vac_id}/apply",
            json={"full_name": cname, "email": email, "phone": f"+1 555 100 000{idx}", "age": 22},
        )
        assert r.status_code == 201
        otp = re.search(r"Verification OTP:\s*(\d{6})", sent[-1]).group(1)
        assert client.post("/api/v1/vacancy-applications/verify-email", json={"email": email, "otp": otp}).status_code == 200

    app_a = db.query(VacancyApplication).filter(VacancyApplication.email == "cand_a@example.com").first()
    app_b = db.query(VacancyApplication).filter(VacancyApplication.email == "cand_b@example.com").first()

    # Accept candidate A -> consumes 1/1 -> vacancy closes automatically
    r_ok = client.post(f"/api/v1/manager/applications/{app_a.id}/accept", json={}, headers=mgr_h)
    assert r_ok.status_code == 200
    assert r_ok.json()["vacancy_openings_remaining"] == 0
    assert r_ok.json()["vacancy_status"] == "CLOSED"

    # Attempting to accept candidate B fails with 409 Conflict and creates NO account
    assert client.post(f"/api/v1/manager/applications/{app_b.id}/accept", json={}, headers=mgr_h).status_code == 409
    assert db.query(User).filter(User.email == "cand_b@example.com").first() is None

    # Closed / full vacancy disappears from public listings & rejects new applications
    assert client.get("/api/v1/vacancies").json()["total"] == 0
    assert (
        client.post(
            f"/api/v1/vacancies/{vac_id}/apply",
            json={"full_name": "Late Entry", "email": "late@example.com", "phone": "+1 555 999 1111", "age": 25},
        ).status_code
        == 400
    )

    # Expired vacancy rejects new applications and hides publicly
    vac_exp = Vacancy(
        reference_code="VAC-EXP-001",
        store_id=store.id,
        job_title="Expired Position",
        openings_total=2,
        openings_filled=0,
        job_description="Expired vacancy test description.",
        responsibilities="Stock shelves",
        required_skills="Stamina",
        application_deadline=datetime.now(timezone.utc) - timedelta(days=1),
        status=VacancyStatus.PUBLISHED,
    )
    db.add(vac_exp)
    db.commit()
    db.refresh(vac_exp)
    assert client.get(f"/api/v1/vacancies/{vac_exp.id}").status_code == 404
    assert (
        client.post(
            f"/api/v1/vacancies/{vac_exp.id}/apply",
            json={"full_name": "Expired Try", "email": "exp@example.com", "phone": "+1 555 888 2222", "age": 24},
        ).status_code
        == 400
    )

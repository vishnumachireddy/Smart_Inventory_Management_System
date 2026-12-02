def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == "StockSense"


def test_direct_public_register_disabled_and_manager_login(client, test_admin_user, test_store):
    # Direct immediate /auth/register bypass must be blocked
    reg_payload = {
        "email": "newuser@stocksense.com",
        "username": "newuser",
        "password": "securepassword123",
        "full_name": "New User",
        "role": "manager"
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 403

    # Legacy /admin-login endpoint must not exist
    assert client.post("/api/v1/auth/admin-login", json={
        "username_or_email": test_admin_user.email,
        "password": "password123"
    }).status_code == 404

    # Valid manager login works
    login_payload = {
        "username_or_email": test_admin_user.email,
        "password": "password123"
    }
    login_res = client.post("/api/v1/auth/manager-login", json=login_payload)
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert "access_token" in login_data
    assert login_data["user"]["username"] == test_admin_user.username
    assert login_data["user"]["role"] == "manager"


def test_invalid_login(client):
    login_res = client.post("/api/v1/auth/login", json={
        "username_or_email": "nonexistent@user.com",
        "password": "wrongpassword"
    })
    assert login_res.status_code == 401

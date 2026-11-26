def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == "StockSense"


def test_user_registration_and_login(client, test_store):
    # Register new user
    reg_payload = {
        "email": "newuser@stocksense.com",
        "username": "newuser",
        "password": "securepassword123",
        "full_name": "New User",
        "role": "staff"
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == "newuser@stocksense.com"

    # Login
    login_payload = {
        "username_or_email": "newuser@stocksense.com",
        "password": "securepassword123"
    }
    login_res = client.post("/api/v1/auth/login", json=login_payload)
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert "access_token" in login_data
    assert login_data["user"]["username"] == "newuser"


def test_invalid_login(client):
    login_res = client.post("/api/v1/auth/login", json={
        "username_or_email": "nonexistent@user.com",
        "password": "wrongpassword"
    })
    assert login_res.status_code == 401

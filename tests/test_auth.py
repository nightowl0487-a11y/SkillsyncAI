def test_register_user_success(client):
    response = client.post("/auth/register", json={
        "name": "Alice",
        "email": "alice@example.com",
        "password": "alicepassword",
        "correct_password": "alicepassword",
    })
    assert response.status_code == 201
    assert response.json() == {"message": "User registered successfully"}


def test_register_user_password_mismatch(client):
    response = client.post("/auth/register", json={
        "name": "Bob",
        "email": "bob@example.com",
        "password": "password123",
        "correct_password": "password456",
    })
    assert response.status_code == 400
    assert response.json()["detail"] == "passwords do not match"


def test_register_user_duplicate_email(client):
    user_data = {
        "name": "User A",
        "email": "duplicate@example.com",
        "password": "password123",
        "correct_password": "password123",
    }
    first = client.post("/auth/register", json=user_data)
    assert first.status_code == 201

    second = client.post("/auth/register", json=user_data)
    assert second.status_code == 400
    assert second.json()["detail"] == "Email already registered"


def test_login_user_success(client):
    client.post("/auth/register", json={
        "name": "Charlie",
        "email": "charlie@example.com",
        "password": "charliepassword",
        "correct_password": "charliepassword",
    })
    response = client.post("/auth/login", json={
        "email": "charlie@example.com",
        "password": "charliepassword",
    })
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


def test_login_user_invalid_credentials(client):
    response = client.post("/auth/login", json={
        "email": "nonexistent@example.com",
        "password": "wrongpassword",
    })
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_verify_user_token(client):
    client.post("/auth/register", json={
        "name": "David",
        "email": "david@example.com",
        "password": "davidpassword",
        "correct_password": "davidpassword",
    })
    login = client.post("/auth/login", json={
        "email": "david@example.com",
        "password": "davidpassword",
    })
    token = login.json()["access_token"]

    response = client.post(
        "/auth/verify-token",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json() == {"message": "Token is valid"}


def test_logout_user(client):
    response = client.post("/auth/logout")
    assert response.status_code == 200
    assert response.json() == {"message": "user logged out successfully"}


def test_current_user_authenticated(client):
    client.post("/auth/register", json={
        "name": "Eve",
        "email": "eve@example.com",
        "password": "evepassword",
        "correct_password": "evepassword",
    })
    login = client.post("/auth/login", json={
        "email": "eve@example.com",
        "password": "evepassword",
    })
    token = login.json()["access_token"]

    response = client.get(
        "/auth/current-user",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Current user details"
    assert response.json()["user"]["sub"] == "eve@example.com"


def test_register_and_login_with_long_password(client):
    long_password = "p" * 100
    user_data = {
        "name": "Frank",
        "email": "frank@example.com",
        "password": long_password,
        "correct_password": long_password,
    }
    register = client.post("/auth/register", json=user_data)
    assert register.status_code == 201

    login = client.post("/auth/login", json={
        "email": "frank@example.com",
        "password": long_password,
    })
    assert login.status_code == 200
    assert "access_token" in login.json()

def test_authentication_rejects_tokens_in_query_strings(client):
    client.post("/auth/register", json={
        "name": "Query Token User",
        "email": "query-token@example.com",
        "password": "query-token-password",
        "correct_password": "query-token-password",
    })
    login = client.post("/auth/login", json={
        "email": "query-token@example.com",
        "password": "query-token-password",
    })
    token = login.json()["access_token"]

    verify = client.post(f"/auth/verify-token?token={token}")
    current_user = client.get(f"/auth/current-user?token={token}")

    assert verify.status_code == 401
    assert current_user.status_code == 401

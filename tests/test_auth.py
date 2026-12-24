import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings


def register(client, email="user@example.com", password="correct-horse-battery"):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": password,
        },
    )


def test_registration_returns_tokens_and_protected_profile(api_client):
    response = register(api_client, email="User@Example.com")

    assert response.status_code == 201
    auth = response.json()
    assert auth["token_type"] == "bearer"
    assert auth["user"]["email"] == "user@example.com"
    assert "password_hash" not in auth["user"]

    profile = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["id"] == auth["user"]["id"]


def test_registration_rejects_duplicate_email_case_insensitively(api_client):
    assert register(api_client).status_code == 201

    response = register(api_client, email="USER@example.com")

    assert response.status_code == 409


def test_login_returns_tokens_and_rejects_invalid_credentials(api_client):
    assert register(api_client).status_code == 201

    invalid_response = api_client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "wrong-password"},
    )
    valid_response = api_client.post(
        "/api/v1/auth/login",
        json={
            "email": "USER@example.com",
            "password": "correct-horse-battery",
        },
    )

    assert invalid_response.status_code == 401
    assert valid_response.status_code == 200
    assert valid_response.json()["refresh_token"]


def test_refresh_rotates_tokens_and_detects_reuse(api_client):
    initial = register(api_client).json()
    rotated = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": initial["refresh_token"]},
    )

    assert rotated.status_code == 200
    rotated_tokens = rotated.json()
    assert rotated_tokens["refresh_token"] != initial["refresh_token"]

    replay = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": initial["refresh_token"]},
    )
    family_token = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated_tokens["refresh_token"]},
    )

    assert replay.status_code == 401
    assert family_token.status_code == 401


def test_logout_revokes_the_refresh_token_family(api_client):
    auth = register(api_client).json()

    logout = api_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": auth["refresh_token"]},
    )
    refresh = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": auth["refresh_token"]},
    )

    assert logout.status_code == 204
    assert refresh.status_code == 401


def test_protected_conversation_uses_authenticated_user(api_client):
    auth = register(api_client).json()
    response = api_client.post(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"title": "My conversation", "first_message": "Hello"},
    )

    assert response.status_code == 201
    assert response.json()["conversation"]["user_id"] == auth["user"]["id"]
    assert response.json()["message"]["content"] == "Hello"


def test_access_endpoint_rejects_invalid_and_refresh_tokens(api_client):
    auth = register(api_client).json()

    invalid = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )
    refresh_as_access = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {auth['refresh_token']}"},
    )

    assert invalid.status_code == 401
    assert refresh_as_access.status_code == 401


def test_access_endpoint_rejects_expired_tokens(api_client):
    now = datetime.now(timezone.utc)
    expired_token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "jti": str(uuid.uuid4()),
            "type": "access",
            "iat": now - timedelta(minutes=2),
            "exp": now - timedelta(minutes=1),
        },
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm="HS256",
    )

    response = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401


def test_registration_rejects_short_password(api_client):
    response = register(api_client, password="short")

    assert response.status_code == 422

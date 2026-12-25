import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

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


def conversation_headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": str(uuid.uuid4()),
    }


def signed_token(
    *,
    token_type="access",
    user_id=None,
    family_id=None,
    expires_delta=timedelta(minutes=5),
):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id or uuid.uuid4()),
        "jti": str(uuid.uuid4()),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
    }
    if family_id is not None:
        payload["family_id"] = str(family_id)
    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm="HS256",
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
        headers=conversation_headers(auth["access_token"]),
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


@pytest.mark.parametrize(
    ("overrides", "expected_status"),
    [
        ({"email": "not-an-email"}, 422),
        ({"full_name": "   "}, 422),
        ({"password": "a" * 129}, 422),
        ({"email": "a" * 145 + "@example.com"}, 422),
    ],
)
def test_registration_rejects_invalid_fields(api_client, overrides, expected_status):
    payload = {
        "email": "user@example.com",
        "full_name": "Test User",
        "password": "correct-horse-battery",
    }
    payload.update(overrides)

    response = api_client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == expected_status


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": "invalid", "password": "some-password"},
        {"email": "user@example.com"},
        {"email": "user@example.com", "password": ""},
    ],
)
def test_login_rejects_invalid_request_fields(api_client, payload):
    response = api_client.post("/api/v1/auth/login", json=payload)

    assert response.status_code == 422


def test_login_rejects_unknown_email(api_client):
    response = api_client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.com", "password": "some-password"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("invalid_token", ["malformed", ""])
def test_refresh_rejects_malformed_or_missing_token(api_client, invalid_token):
    response = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": invalid_token},
    )

    assert response.status_code in {401, 422}


def test_refresh_rejects_access_token(api_client):
    access_token = signed_token()

    response = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": access_token},
    )

    assert response.status_code == 401


def test_refresh_rejects_expired_or_unregistered_refresh_token(api_client):
    expired = signed_token(
        token_type="refresh",
        family_id=uuid.uuid4(),
        expires_delta=timedelta(seconds=-1),
    )
    unregistered = signed_token(
        token_type="refresh",
        family_id=uuid.uuid4(),
    )

    expired_response = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": expired},
    )
    unregistered_response = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": unregistered},
    )

    assert expired_response.status_code == 401
    assert unregistered_response.status_code == 401


def test_logout_rejects_invalid_refresh_token(api_client):
    response = api_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": "not-a-jwt"},
    )

    assert response.status_code == 401


def test_logout_is_idempotent_for_unregistered_valid_refresh_token(api_client):
    token = signed_token(token_type="refresh", family_id=uuid.uuid4())

    response = api_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": token},
    )

    assert response.status_code == 204


def test_current_user_rejects_missing_authorization(api_client):
    response = api_client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_current_user_rejects_token_for_nonexistent_user(api_client):
    token = signed_token()

    response = api_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"first_message": ""},
        {"first_message": "x" * 10001},
        {"title": "", "first_message": "Hello"},
        {"title": "x" * 251, "first_message": "Hello"},
    ],
)
def test_conversation_rejects_invalid_payload(api_client, payload):
    auth = register(api_client).json()

    response = api_client.post(
        "/api/v1/conversations",
        headers=conversation_headers(auth["access_token"]),
        json=payload,
    )

    assert response.status_code == 422


def test_conversation_rejects_invalid_bearer_token(api_client):
    response = api_client.post(
        "/api/v1/conversations",
        headers=conversation_headers("invalid"),
        json={"first_message": "Hello"},
    )

    assert response.status_code == 401


def test_conversation_uses_default_title(api_client):
    auth = register(api_client).json()

    response = api_client.post(
        "/api/v1/conversations",
        headers=conversation_headers(auth["access_token"]),
        json={"first_message": "Hello"},
    )

    assert response.status_code == 201
    assert response.json()["conversation"]["title"] == "New Conversation"


def test_conversation_accepts_maximum_title_length(api_client):
    auth = register(api_client).json()
    title = "x" * 250

    response = api_client.post(
        "/api/v1/conversations",
        headers=conversation_headers(auth["access_token"]),
        json={"title": title, "first_message": "Hello"},
    )

    assert response.status_code == 201
    assert response.json()["conversation"]["title"] == title


def test_get_conversation_messages_serializes_message_models(api_client):
    auth = register(api_client).json()
    headers = conversation_headers(auth["access_token"])
    created = api_client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"title": "Messages", "first_message": "First message"},
    )
    conversation_id = created.json()["conversation"]["id"]

    response = api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=headers,
    )

    assert response.status_code == 200
    messages = response.json()
    created_message = created.json()["message"]
    assert len(messages) == 1
    assert messages[0]["id"] == created_message["id"]
    assert messages[0]["conversation_id"] == conversation_id
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "First message"
    assert "created_at" in messages[0]


def test_get_conversation_messages_returns_empty_list_for_no_messages(api_client):
    auth = register(api_client).json()
    headers = conversation_headers(auth["access_token"])
    created = api_client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"title": "Messages", "first_message": "First message"},
    )
    conversation_id = created.json()["conversation"]["id"]

    response = api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages?offset=1",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == []


def test_get_conversation_messages_validates_conversation_id(api_client):
    auth = register(api_client).json()

    response = api_client.get(
        "/api/v1/conversations/not-a-uuid/messages",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )

    assert response.status_code == 422

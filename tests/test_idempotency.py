import uuid


def register(client, email="idempotency@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Idempotency Test",
            "password": "correct-horse-battery",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_conversation(client, token, key, title="One", message="Hello"):
    return client.post(
        "/api/v1/conversations",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": key,
        },
        json={"title": title, "first_message": message},
    )


def test_same_key_and_payload_replays_original_response(api_client):
    auth = register(api_client)
    key = str(uuid.uuid4())

    first = create_conversation(api_client, auth["access_token"], key)
    retry = create_conversation(api_client, auth["access_token"], key)
    listed = api_client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )
    conversation_id = first.json()["conversation"]["id"]
    messages = api_client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )

    assert first.status_code == retry.status_code == 201
    assert retry.json() == first.json()
    assert len(listed.json()) == 1
    assert len(messages.json()) == 1


def test_different_keys_create_distinct_conversations(api_client):
    auth = register(api_client)

    first = create_conversation(
        api_client,
        auth["access_token"],
        str(uuid.uuid4()),
    )
    second = create_conversation(
        api_client,
        auth["access_token"],
        str(uuid.uuid4()),
    )

    assert first.status_code == second.status_code == 201
    assert (
        first.json()["conversation"]["id"]
        != second.json()["conversation"]["id"]
    )


def test_same_key_with_different_payload_returns_conflict(api_client):
    auth = register(api_client)
    key = str(uuid.uuid4())

    first = create_conversation(
        api_client,
        auth["access_token"],
        key,
        title="Original",
        message="Original message",
    )
    changed_payload = create_conversation(
        api_client,
        auth["access_token"],
        key,
        title="Changed",
        message="Different message",
    )
    listed = api_client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )

    assert first.status_code == 201
    assert changed_payload.status_code == 409
    assert changed_payload.json()["detail"] == (
        "Idempotency key reused with a different request."
    )
    assert len(listed.json()) == 1
    assert listed.json()[0]["title"] == "Original"


def test_idempotency_keys_are_scoped_per_authenticated_user(api_client):
    first_user = register(api_client, email="first-idempotency@example.com")
    second_user = register(api_client, email="second-idempotency@example.com")
    key = str(uuid.uuid4())

    first = create_conversation(api_client, first_user["access_token"], key)
    second = create_conversation(api_client, second_user["access_token"], key)

    assert first.status_code == second.status_code == 201
    assert (
        first.json()["conversation"]["id"]
        != second.json()["conversation"]["id"]
    )


def test_create_conversation_requires_idempotency_key(api_client):
    auth = register(api_client)

    response = api_client.post(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"title": "Missing key", "first_message": "Hello"},
    )

    assert response.status_code == 422


def test_create_conversation_rejects_empty_or_oversized_idempotency_key(api_client):
    auth = register(api_client)
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    empty = api_client.post(
        "/api/v1/conversations",
        headers={**headers, "Idempotency-Key": ""},
        json={"title": "Empty key", "first_message": "Hello"},
    )
    oversized = api_client.post(
        "/api/v1/conversations",
        headers={**headers, "Idempotency-Key": "x" * 256},
        json={"title": "Long key", "first_message": "Hello"},
    )

    assert empty.status_code == 422
    assert oversized.status_code == 422


def test_invalid_payload_does_not_consume_idempotency_key(api_client):
    auth = register(api_client)
    key = str(uuid.uuid4())
    headers = {
        "Authorization": f"Bearer {auth['access_token']}",
        "Idempotency-Key": key,
    }

    invalid = api_client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"title": "Invalid", "first_message": ""},
    )
    valid_retry = create_conversation(
        api_client,
        auth["access_token"],
        key,
        title="Valid",
        message="Hello",
    )

    assert invalid.status_code == 422
    assert valid_retry.status_code == 201

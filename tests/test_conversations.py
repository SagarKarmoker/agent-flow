import uuid


def register_user(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Conversation Test",
            "password": "correct-horse-battery",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_conversation(client, token, title="Test conversation", message="Hello"):
    return client.post(
        "/api/v1/conversations",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": str(uuid.uuid4()),
        },
        json={"title": title, "first_message": message},
    )


def send_message(client, token, conversation_id, key, content):
    return client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": key,
        },
        json={"content": content},
    )


def test_list_conversations_returns_only_current_users_conversations(api_client):
    first_user = register_user(api_client, "first@example.com")
    second_user = register_user(api_client, "second@example.com")
    first_token = first_user["access_token"]

    first_conversation = create_conversation(
        api_client, first_token, title="First"
    ).json()["conversation"]
    second_conversation = create_conversation(
        api_client, first_token, title="Second"
    ).json()["conversation"]
    other_users_conversation = create_conversation(
        api_client,
        second_user["access_token"],
        title="Private",
    ).json()["conversation"]

    response = api_client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {first_token}"},
    )

    assert response.status_code == 200
    returned_ids = {item["id"] for item in response.json()}
    assert returned_ids == {first_conversation["id"], second_conversation["id"]}
    assert other_users_conversation["id"] not in returned_ids


def test_list_conversations_returns_empty_list_when_user_has_none(api_client):
    auth = register_user(api_client, "empty@example.com")

    response = api_client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_list_conversations_supports_limit_and_offset(api_client):
    auth = register_user(api_client, "pagination@example.com")
    token = auth["access_token"]
    created_ids = [
        create_conversation(api_client, token, title=f"Conversation {index}").json()[
            "conversation"
        ]["id"]
        for index in range(3)
    ]

    first_page = api_client.get(
        "/api/v1/conversations?limit=2&offset=0",
        headers={"Authorization": f"Bearer {token}"},
    )
    second_page = api_client.get(
        "/api/v1/conversations?limit=2&offset=2",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert first_page.status_code == second_page.status_code == 200
    assert len(first_page.json()) == 2
    assert len(second_page.json()) == 1
    returned_ids = {
        item["id"] for item in first_page.json() + second_page.json()
    }
    assert returned_ids == set(created_ids)


def test_list_conversations_requires_authentication(api_client):
    response = api_client.get("/api/v1/conversations")

    assert response.status_code == 401


def test_list_conversations_validates_pagination(api_client):
    auth = register_user(api_client, "invalid-pagination@example.com")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    zero_limit = api_client.get(
        "/api/v1/conversations?limit=0",
        headers=headers,
    )
    negative_offset = api_client.get(
        "/api/v1/conversations?offset=-1",
        headers=headers,
    )
    excessive_limit = api_client.get(
        "/api/v1/conversations?limit=101",
        headers=headers,
    )

    assert zero_limit.status_code == 422
    assert negative_offset.status_code == 422
    assert excessive_limit.status_code == 422


def test_message_list_is_scoped_to_owner(api_client):
    owner = register_user(api_client, "owner@example.com")
    other = register_user(api_client, "other@example.com")
    conversation = create_conversation(
        api_client,
        owner["access_token"],
        message="Private message",
    ).json()["conversation"]

    response = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers={"Authorization": f"Bearer {other['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_message_list_requires_authentication(api_client):
    response = api_client.get(
        f"/api/v1/conversations/{uuid.uuid4()}/messages"
    )

    assert response.status_code == 401


def test_message_list_validates_pagination(api_client):
    auth = register_user(api_client, "message-pagination@example.com")
    conversation = create_conversation(
        api_client,
        auth["access_token"],
    ).json()["conversation"]
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    zero_limit = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages?limit=0",
        headers=headers,
    )
    excessive_limit = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages?limit=101",
        headers=headers,
    )
    negative_offset = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages?offset=-1",
        headers=headers,
    )

    assert zero_limit.status_code == 422
    assert excessive_limit.status_code == 422
    assert negative_offset.status_code == 422


def test_send_message_creates_and_replays_idempotently(api_client):
    auth = register_user(api_client, "send-message@example.com")
    token = auth["access_token"]
    conversation = create_conversation(api_client, token).json()["conversation"]
    key = str(uuid.uuid4())

    first = send_message(
        api_client,
        token,
        conversation["id"],
        key,
        "Follow-up message",
    )
    retry = send_message(
        api_client,
        token,
        conversation["id"],
        key,
        "Follow-up message",
    )
    changed_payload = send_message(
        api_client,
        token,
        conversation["id"],
        key,
        "Different message",
    )
    messages = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert first.status_code == 201
    assert first.json()["role"] == "user"
    assert first.json()["content"] == "Follow-up message"
    assert retry.status_code == 201
    assert retry.json() == first.json()
    assert changed_payload.status_code == 409
    assert len(messages.json()) == 2
    assert sum(
        message["content"] == "Follow-up message"
        for message in messages.json()
    ) == 1


def test_send_message_cannot_access_another_users_conversation(api_client):
    owner = register_user(api_client, "send-message-owner@example.com")
    other_user = register_user(api_client, "send-message-other@example.com")
    conversation = create_conversation(
        api_client,
        owner["access_token"],
    ).json()["conversation"]

    response = send_message(
        api_client,
        other_user["access_token"],
        conversation["id"],
        str(uuid.uuid4()),
        "Unauthorized message",
    )
    owner_messages = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
    )

    assert response.status_code == 404
    assert len(owner_messages.json()) == 1


def test_delete_conversation_soft_deletes_it(api_client):
    auth = register_user(api_client, "delete@example.com")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    conversation = create_conversation(
        api_client,
        auth["access_token"],
    ).json()["conversation"]

    deleted = api_client.delete(
        f"/api/v1/conversations/{conversation['id']}",
        headers=headers,
    )
    listed = api_client.get("/api/v1/conversations", headers=headers)
    messages = api_client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=headers,
    )

    assert deleted.status_code == 200
    assert deleted.json() == {"detail": "Conversation deleted successfully."}
    assert all(
        item["id"] != conversation["id"]
        for item in listed.json()
    )
    assert messages.status_code == 200
    assert messages.json() == []


def test_delete_conversation_returns_404_for_missing_or_deleted_id(api_client):
    auth = register_user(api_client, "delete-missing@example.com")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    conversation = create_conversation(
        api_client,
        auth["access_token"],
    ).json()["conversation"]
    url = f"/api/v1/conversations/{conversation['id']}"

    first_delete = api_client.delete(url, headers=headers)
    repeated_delete = api_client.delete(url, headers=headers)
    nonexistent_delete = api_client.delete(
        f"/api/v1/conversations/{uuid.uuid4()}",
        headers=headers,
    )

    assert first_delete.status_code == 200
    assert repeated_delete.status_code == 404
    assert nonexistent_delete.status_code == 404


def test_delete_conversation_cannot_delete_another_users_conversation(api_client):
    owner = register_user(api_client, "delete-owner@example.com")
    other = register_user(api_client, "delete-other@example.com")
    conversation = create_conversation(
        api_client,
        owner["access_token"],
    ).json()["conversation"]

    response = api_client.delete(
        f"/api/v1/conversations/{conversation['id']}",
        headers={"Authorization": f"Bearer {other['access_token']}"},
    )
    owner_list = api_client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
    )

    assert response.status_code == 404
    assert [item["id"] for item in owner_list.json()] == [conversation["id"]]


def test_delete_conversation_requires_authentication(api_client):
    response = api_client.delete(f"/api/v1/conversations/{uuid.uuid4()}")

    assert response.status_code == 401


def test_delete_conversation_validates_id(api_client):
    auth = register_user(api_client, "delete-invalid-id@example.com")

    response = api_client.delete(
        "/api/v1/conversations/not-a-uuid",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
    )

    assert response.status_code == 422

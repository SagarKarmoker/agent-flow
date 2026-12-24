from fastapi.testclient import TestClient

from app.main import app


def test_root_returns_application_details():
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert response.json() == {
        "application": app.title,
        "version": app.version,
        "message": "welcome to agentflow backend using fastapi",
    }


def test_health_endpoint_returns_service_status():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "agentflow"}


def test_conversation_router_is_mounted_under_api_v1():
    route = app.openapi()["paths"]["/api/v1/conversations"]

    assert "post" in route


def test_conversation_route_is_not_mounted_without_api_prefix():
    response = TestClient(app).post("/conversations", json={})

    assert response.status_code == 404


def test_conversation_route_requires_authentication():
    response = TestClient(app).post(
        "/api/v1/conversations",
        json={"first_message": "Hello"},
    )

    assert response.status_code == 501
    assert response.json() == {"detail": "Authentication is not implemented"}

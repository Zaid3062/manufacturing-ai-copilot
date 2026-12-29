"""Smoke and contract tests for the first milestone."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_returns_200_and_request_id() -> None:
    application = create_app(Settings(_env_file=None, app_env="test"))
    with TestClient(application) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_openapi_documents_health_endpoint() -> None:
    application = create_app(Settings(_env_file=None, app_env="test"))
    with TestClient(application) as client:
        spec = client.get("/openapi.json").json()

    assert "/health" in spec["paths"]
    assert spec["paths"]["/health"]["get"]["responses"]["200"]


def test_unexpected_server_error_returns_safe_response() -> None:
    application = create_app(Settings(_env_file=None, app_env="test"))

    @application.get("/test-only-error")
    def broken_endpoint():  # type: ignore[no-untyped-def]
        raise RuntimeError("internal secret should not appear in response")

    with TestClient(application) as client:
        response = client.get("/test-only-error")

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert "internal secret" not in response.text
    assert response.headers["X-Request-ID"] == response.json()["request_id"]

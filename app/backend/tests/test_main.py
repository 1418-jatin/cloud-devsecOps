from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "cloudpulse-backend"


def test_readiness_endpoint():
    response = client.get("/api/ready")
    assert response.status_code == 200
    assert response.json()["ready"] is True


def test_list_and_create_service():
    list_res = client.get("/api/services")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 3

    create_res = client.post(
        "/api/services",
        json={
            "name": "Inventory API",
            "environment": "production",
            "status": "healthy",
            "owner_team": "commerce-sre",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["id"] == "inventory-api"
    assert created["status"] == "healthy"

    del_res = client.delete("/api/services/inventory-api")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] == "inventory-api"


def test_prometheus_metrics_exposed():
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "cloudpulse_monitored_services_total" in res.text

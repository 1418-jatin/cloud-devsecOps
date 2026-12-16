import json
import os
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
GIT_SHA = os.getenv("GIT_SHA", "local-dev")
REDIS_HOST = os.getenv("REDIS_HOST", "")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

app = FastAPI(
    title="CloudPulse Service Status API",
    version=APP_VERSION,
    description="Microservice health & incident tracking API with Prometheus observability.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus metrics
REQUEST_COUNT = Counter(
    "cloudpulse_http_requests_total",
    "Total HTTP requests handled by CloudPulse backend",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "cloudpulse_http_request_duration_seconds",
    "Request latency in seconds",
    ["endpoint"],
)
ACTIVE_SERVICES_GAUGE = Gauge(
    "cloudpulse_monitored_services_total",
    "Number of monitored services by status",
    ["status"],
)


class ServiceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=64)
    environment: str = Field(default="production", pattern="^(dev|staging|production)$")
    status: str = Field(default="healthy", pattern="^(healthy|degraded|down)$")
    owner_team: str = Field(default="platform-sre", min_length=2, max_length=64)


class ServiceRecord(ServiceCreate):
    id: str
    updated_at: str


# In-memory fallback store (optionally backed by Redis when REDIS_HOST is configured)
DEFAULT_SERVICES: Dict[str, Dict] = {
    "auth-gateway": {
        "id": "auth-gateway",
        "name": "Auth Gateway",
        "environment": "production",
        "status": "healthy",
        "owner_team": "iam-core",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    "payment-processor": {
        "id": "payment-processor",
        "name": "Payment Processor",
        "environment": "production",
        "status": "healthy",
        "owner_team": "fintech-sre",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
    "notification-worker": {
        "id": "notification-worker",
        "name": "Notification Worker",
        "environment": "staging",
        "status": "degraded",
        "owner_team": "messaging",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    },
}

_memory_store: Dict[str, Dict] = dict(DEFAULT_SERVICES)


def _get_redis_client():
    if not REDIS_HOST or redis is None:
        return None
    try:
        client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True, socket_timeout=1.5)
        client.ping()
        return client
    except Exception:
        return None


def _load_services() -> Dict[str, Dict]:
    client = _get_redis_client()
    if client is not None:
        raw = client.get("cloudpulse:services")
        if raw:
            return json.loads(raw)
        client.set("cloudpulse:services", json.dumps(_memory_store))
        return dict(_memory_store)
    return dict(_memory_store)


def _save_services(data: Dict[str, Dict]) -> None:
    _memory_store.clear()
    _memory_store.update(data)
    client = _get_redis_client()
    if client is not None:
        client.set("cloudpulse:services", json.dumps(data))


def _refresh_gauges(services: Dict[str, Dict]) -> None:
    counts = {"healthy": 0, "degraded": 0, "down": 0}
    for svc in services.values():
        st = svc.get("status", "healthy")
        counts[st] = counts.get(st, 0) + 1
    for st, count in counts.items():
        ACTIVE_SERVICES_GAUGE.labels(status=st).set(count)


@app.middleware("http")
async def track_metrics(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    endpoint = request.url.path
    if endpoint != "/metrics":
        REQUEST_COUNT.labels(method=request.method, endpoint=endpoint, status=str(response.status_code)).inc()
        REQUEST_LATENCY.labels(endpoint=endpoint).observe(elapsed)
    return response


@app.get("/api/health")
def liveness_probe():
    return {
        "status": "ok",
        "service": "cloudpulse-backend",
        "version": APP_VERSION,
        "git_sha": GIT_SHA,
    }


@app.get("/api/ready")
def readiness_probe():
    redis_connected = _get_redis_client() is not None if REDIS_HOST else True
    return {
        "ready": True,
        "storage": "redis" if (REDIS_HOST and redis_connected) else "in-memory",
    }


@app.get("/api/services", response_model=List[ServiceRecord])
def list_services(environment: Optional[str] = None):
    services = _load_services()
    _refresh_gauges(services)
    items = list(services.values())
    if environment:
        items = [s for s in items if s["environment"] == environment]
    return items


@app.post("/api/services", response_model=ServiceRecord, status_code=201)
def register_service(payload: ServiceCreate):
    services = _load_services()
    service_id = payload.name.lower().replace(" ", "-")
    record = {
        "id": service_id,
        "name": payload.name,
        "environment": payload.environment,
        "status": payload.status,
        "owner_team": payload.owner_team,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    services[service_id] = record
    _save_services(services)
    _refresh_gauges(services)
    return record


@app.delete("/api/services/{service_id}", status_code=200)
def delete_service(service_id: str):
    services = _load_services()
    if service_id not in services:
        raise HTTPException(status_code=404, detail=f"Service '{service_id}' not found")
    removed = services.pop(service_id)
    _save_services(services)
    _refresh_gauges(services)
    return {"deleted": removed["id"]}


@app.get("/metrics")
def prometheus_metrics():
    services = _load_services()
    _refresh_gauges(services)
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

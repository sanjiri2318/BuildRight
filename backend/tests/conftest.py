"""Tests use their own database."""
import os
import tempfile

_dir = tempfile.mkdtemp(prefix="buildright-test-")
os.environ.update(BUILDRIGHT_DB=os.environ.get("BUILDRIGHT_TEST_DB") or f"sqlite:///{_dir}/test.db", BUILDRIGHT_SECRET="test-secret-" * 4)

import pytest  # noqa: E402
from app.schemas.operations import Operation  # noqa: E402
from app.schemas.plan import FT, Plan, Plot  # noqa: E402


@pytest.fixture
def make():
    def _make(w=40, d=60, side="N", road=30, floors=1):
        return Plan(plot=Plot(width_m=w * FT, depth_m=d * FT, road_sides=[side], road_width_m=road * FT), floors=floors)
    return _make


@pytest.fixture
def op():
    return lambda name, **p: Operation(op=name, params=p)


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.auth import attempts
    from app.main import app
    from app.models.db import Base, engine
    attempts._seen.clear()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def user(client):
    r = client.post("/api/v1/auth/signup", json={"email": "a@example.com", "password": "long enough"})
    client.headers["Authorization"] = "Bearer " + r.json()["token"]
    return client

import os
import sys
import tempfile
from pathlib import Path

# Tests never touch the development database.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    async def no_loop():
        """Tests advance the rig themselves."""

    monkeypatch.setattr(main, "simulation_loop", no_loop)
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def login(client):
    def _login(username):
        r = client.post("/api/token", data={"username": username, "password": "password123"})
        assert r.status_code == 200
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _login

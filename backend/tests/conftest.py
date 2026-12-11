import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["STORAGE_DIR"] = _tmp
os.environ["OCR_ENGINE"] = "none"
os.environ.pop("LLM_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def ids():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        yield seed(db)


@pytest.fixture()
def client(ids):
    return TestClient(app)


def login(client, email, password="password123") -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def parent(client):
    return login(client, "puneet@demo.in")


@pytest.fixture()
def coach(client):
    return login(client, "rahul@demo.in")


@pytest.fixture()
def other_parent(client):
    return login(client, "vikram@demo.in")

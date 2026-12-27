import os
import secrets
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Use an isolated temp SQLite database and strong ephemeral test secrets so dev DB stays untouched
_tmp_dir = tempfile.mkdtemp(prefix="packo_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test_packo.db'}"
os.environ["REPORTS_DIR"] = str(Path(_tmp_dir) / "reports")
os.environ["ML_MODELS_DIR"] = str(Path(_tmp_dir) / "ml_artifacts")
os.environ["ENVIRONMENT"] = "development"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["DEFAULT_ADMIN_EMAIL"] = "admin.test@example.org"
os.environ["DEFAULT_ADMIN_PASSWORD"] = f"T3st!Adm-{secrets.token_hex(8)}"
os.environ["DEFAULT_DEMO_USER_EMAIL"] = "demo.test@example.org"
os.environ["DEFAULT_DEMO_USER_PASSWORD"] = f"T3st!Usr-{secrets.token_hex(8)}"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.api.auth import login_rate_limiter, register_rate_limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.core.config import settings  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    login_rate_limiter.reset()
    register_rate_limiter.reset()
    yield
    login_rate_limiter.reset()
    register_rate_limiter.reset()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def get_auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def user_headers(client: TestClient) -> dict[str, str]:
    return get_auth_headers(client, settings.DEFAULT_DEMO_USER_EMAIL, settings.DEFAULT_DEMO_USER_PASSWORD)


@pytest.fixture(scope="session")
def admin_headers(client: TestClient) -> dict[str, str]:
    return get_auth_headers(client, settings.DEFAULT_ADMIN_EMAIL, settings.DEFAULT_ADMIN_PASSWORD)

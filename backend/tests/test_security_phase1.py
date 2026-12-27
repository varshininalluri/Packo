import secrets
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.database.base import Base
import app.models  # noqa: F401
from app.models.user import User
from seed.run_seed import seed_database


def _valid_secret() -> str:
    return secrets.token_urlsafe(48)


def _valid_admin_pw() -> str:
    return f"Pr1v!Adm-{secrets.token_hex(8)}"


def test_settings_rejects_missing_and_short_secret_key():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, SECRET_KEY="", DEFAULT_ADMIN_PASSWORD=_valid_admin_pw())

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, SECRET_KEY="short-key-only", DEFAULT_ADMIN_PASSWORD=_valid_admin_pw())


@pytest.mark.parametrize(
    "bad_secret",
    [
        "dev-only-secret-key-change-in-production-packsense-2026",
        "change-this-to-a-long-random-secret-key-min-32-chars",
        "<REPLACE_WITH_A_RANDOM_SECRET_KEY_AT_LEAST_32_CHARACTERS>",
    ],
)
def test_settings_rejects_public_default_and_placeholder_secrets(bad_secret: str):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, SECRET_KEY=bad_secret, DEFAULT_ADMIN_PASSWORD=_valid_admin_pw())


@pytest.mark.parametrize(
    "bad_pw",
    [
        "",
        "short1!",
        "Admin@PackSense2026!",
        "User@PackSense2026!",
        "<REPLACE_WITH_PRIVATE_ADMIN_PASSWORD_MIN_12_CHARS>",
    ],
)
def test_settings_rejects_missing_weak_and_default_admin_password(bad_pw: str):
    with pytest.raises(ValidationError, match="DEFAULT_ADMIN_PASSWORD"):
        Settings(_env_file=None, SECRET_KEY=_valid_secret(), DEFAULT_ADMIN_PASSWORD=bad_pw)


def test_settings_accepts_strong_private_values():
    s = Settings(
        _env_file=None,
        SECRET_KEY=_valid_secret(),
        DEFAULT_ADMIN_PASSWORD=_valid_admin_pw(),
        ENVIRONMENT="production",
    )
    assert s.is_development is False
    assert len(s.SECRET_KEY) >= 32


def test_seed_skips_demo_account_outside_development(monkeypatch, tmp_path):
    from seed import run_seed as rs

    db_url = f"sqlite:///{tmp_path / 'prod_seed.db'}"
    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    TestSession = sessionmaker(bind=eng)

    prod_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL=db_url,
        SECRET_KEY=_valid_secret(),
        DEFAULT_ADMIN_EMAIL="realadmin@example.org",
        DEFAULT_ADMIN_PASSWORD=_valid_admin_pw(),
        DEFAULT_DEMO_USER_EMAIL="demo.should.not.seed@example.org",
        DEFAULT_DEMO_USER_PASSWORD=_valid_admin_pw(),
    )
    monkeypatch.setattr(rs, "settings", prod_settings)

    with TestSession() as db:
        seed_database(db)
        emails = {u.email for u in db.query(User).all()}

    assert "realadmin@example.org" in emails
    assert "demo.should.not.seed@example.org" not in emails


def test_login_rate_limiting_returns_429(client):
    from app.api.auth import login_rate_limiter

    for i in range(login_rate_limiter.max_requests):
        r = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.org", "password": "wrong-password"},
        )
        assert r.status_code == 401, f"Attempt {i + 1} should return 401, got {r.status_code}"

    blocked = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.org", "password": "wrong-password"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_register_rate_limiting_returns_429(client):
    from app.api.auth import register_rate_limiter

    for i in range(register_rate_limiter.max_requests):
        r = client.post(
            "/api/auth/register",
            json={
                "full_name": f"Rate Test {i}",
                "email": f"ratetest.{i}.{secrets.token_hex(4)}@example.org",
                "password": "ValidPassword123!",
            },
        )
        assert r.status_code == 201, f"Attempt {i + 1} should return 201, got {r.status_code}: {r.text}"

    blocked = client.post(
        "/api/auth/register",
        json={
            "full_name": "Rate Blocked",
            "email": f"ratetest.blocked.{secrets.token_hex(4)}@example.org",
            "password": "ValidPassword123!",
        },
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers

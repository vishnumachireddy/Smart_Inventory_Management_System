import pytest
from pydantic import BaseModel, EmailStr, ValidationError

from app.core.config import Settings, _DEV_SECRET_KEY_FALLBACK
from app.core.security import get_password_hash, verify_password
from app.database import seed
from app.models.auth import User, UserRole


def test_email_validator_available_for_pydantic_emailstr():
    class Probe(BaseModel):
        email: EmailStr

    parsed = Probe(email="ops@example.com")
    assert parsed.email == "ops@example.com"


def test_pg8000_available_for_postgres_url_normalization():
    import pg8000  # noqa: F401
    from app.database.connection import get_normalized_database_url

    normalized = get_normalized_database_url("postgresql://user:pass@db.example.com/neondb?sslmode=require")
    assert normalized.startswith("postgresql+pg8000://")


def test_production_rejects_dev_fallback_and_short_secret_key():
    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", SECRET_KEY=_DEV_SECRET_KEY_FALLBACK)

    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", SECRET_KEY="short-secret")

    prod_settings = Settings(
        APP_ENV="production",
        SECRET_KEY="a" * 40,
        ALLOWED_ORIGINS="*, https://frontend.example.com ",
        FRONTEND_BASE_URL="https://frontend.example.com",
    )
    assert prod_settings.cors_origins == ["https://frontend.example.com"]
    assert prod_settings.AI_PROVIDER == "local"
    assert prod_settings.AI_API_KEY == ""


def test_smtp_username_and_smtp_user_both_bind(monkeypatch):
    monkeypatch.setenv("SMTP_USERNAME", "brevo-login@smtp-brevo.com")
    monkeypatch.delenv("SMTP_USER", raising=False)
    s_render = Settings(_env_file=None)
    assert s_render.SMTP_USER == "brevo-login@smtp-brevo.com"

    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.setenv("SMTP_USER", "local-login@smtp-brevo.com")
    s_local = Settings(_env_file=None)
    assert s_local.SMTP_USER == "local-login@smtp-brevo.com"


def test_production_seed_never_keeps_demo_passwords(monkeypatch):
    prod_settings = Settings(APP_ENV="production", SECRET_KEY="b" * 40)
    monkeypatch.setattr(seed, "settings", prod_settings)
    monkeypatch.delenv("SEED_MANAGER_PASSWORD", raising=False)
    monkeypatch.delenv("ROTATE_SEEDED_PASSWORDS", raising=False)

    generated = seed._resolve_seed_password("SEED_MANAGER_PASSWORD", "manager123")
    assert generated != "manager123"
    assert len(generated) >= 24

    demo_user = User(
        email="manager@stocksense.com",
        username="manager",
        hashed_password=get_password_hash("manager123"),
        full_name="Sarah Jenkins (Store Manager)",
        role=UserRole.MANAGER,
        is_active=True,
    )
    seed._sync_seeded_password(demo_user, "SEED_MANAGER_PASSWORD", "manager123")
    assert not verify_password("manager123", demo_user.hashed_password)

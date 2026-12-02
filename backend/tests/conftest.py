import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["SQLALCHEMY_NO_CYTHON"] = "1"
os.environ["TESTING"] = "1"
os.environ["DATABASE_URL"] = "sqlite:///./test_stocksense.db"
os.environ["SMTP_HOST"] = ""
os.environ["SMTP_FROM_EMAIL"] = ""
os.environ["SMTP_USER"] = ""
os.environ["SMTP_PASSWORD"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from app.core.security import create_access_token, get_password_hash
from app.models.auth import User, Store, StoreMembership, UserRole

# Test database engine
TEST_DB_URL = "sqlite:///./test_stocksense.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    if os.path.exists("./test_stocksense.db"):
        try:
            os.remove("./test_stocksense.db")
        except Exception:
            pass


@pytest.fixture(autouse=True)
def reset_in_memory_caches():
    from app.core.permissions import invalidate_auth_cache
    from app.routers.auth import invalidate_user_enrich_cache
    from app.core.cache import backend_cache

    invalidate_auth_cache()
    invalidate_user_enrich_cache()
    backend_cache.clear()
    yield
    invalidate_auth_cache()
    invalidate_user_enrich_cache()
    backend_cache.clear()


@pytest.fixture
def db():
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_store(db):
    store = db.query(Store).filter(Store.code == "TEST-01").first()
    if not store:
        store = Store(
            name="Test Supermarket",
            code="TEST-01",
            currency="USD",
            tax_rate=0.08,
            is_active=True
        )
        db.add(store)
        db.commit()
        db.refresh(store)
    return store


@pytest.fixture
def test_admin_user(db, test_store):
    user = db.query(User).filter(User.email == "testmanager@stocksense.com").first()
    if not user:
        user = User(
            email="testmanager@stocksense.com",
            username="testmanager",
            hashed_password=get_password_hash("password123"),
            full_name="Test Manager",
            role=UserRole.MANAGER,
            is_active=True,
            is_superuser=False,
        )
        db.add(user)
        db.flush()
        membership = StoreMembership(
            user_id=user.id,
            store_id=test_store.id,
            role=UserRole.MANAGER,
            is_default=True
        )
        db.add(membership)
        db.commit()
        db.refresh(user)
    return user


@pytest.fixture
def admin_headers(test_admin_user, test_store):
    token = create_access_token(
        subject=test_admin_user.id,
        claims={"role": "manager", "email": test_admin_user.email}
    )
    return {
        "Authorization": f"Bearer {token}",
        "X-Store-Id": str(test_store.id)
    }


@pytest.fixture
def manager_headers(admin_headers):
    return admin_headers

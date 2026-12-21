"""Test fixtures.

Use an in-memory SQLite database so tests never touch the dev DB (kyb_demo.db).
Override the get_db dependency at the app level - this is the standard
FastAPI pattern for dependency injection in tests.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Company, CompanySource

TEST_API_KEY = "demo-key"

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    company = Company(
        name="深圳测试科技有限公司",
        registration_number="TEST-001",
        jurisdiction="CN",
        status="active",
        risk_level="low",
    )
    company.sources.extend(
        [
            CompanySource(
                source_name="registry", field_name="name",
                field_value="深圳测试科技有限公司", confidence=1.0,
            ),
            CompanySource(
                source_name="registry", field_name="status",
                field_value="active", confidence=1.0,
            ),
        ]
    )
    db.add(company)
    db.commit()
    db.close()
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}

"""Top-level pytest configuration.

Provides the ``postgres_engine`` fixture for integration tests.
Set ``POSTGRES_TEST_URL`` to a real PostgreSQL URL to enable them:

    POSTGRES_TEST_URL=postgresql+psycopg://...@localhost:5432/network_compass \
        pytest tests/integration/ -m integration
"""

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, text

from app.infrastructure.database import Base


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires a live PostgreSQL database (set POSTGRES_TEST_URL)",
    )


@pytest.fixture(scope="session")
def postgres_url() -> str:
    url = os.environ.get("POSTGRES_TEST_URL", "")
    if not url:
        pytest.skip("POSTGRES_TEST_URL not set — skipping PostgreSQL integration tests")
    return url


@pytest.fixture(scope="session")
def postgres_engine(postgres_url: str) -> Iterator[Engine]:
    engine = create_engine(postgres_url, echo=False)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()

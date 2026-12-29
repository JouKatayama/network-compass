"""NFR-SEC-18: an ID in the path longer than anything stored is refused, never a server error.

Every route with a path parameter is called with a 100-character ID, for each role, with every
switch on. The audit records of TSTE and TCI hold IDs of at most 64 characters, so a longer one
used to fail inside the audit and answer 500.
"""

import re
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database import Base
from app.main import create_app
from app.settings import ApiEnvironment, ApiSettings

LONG = "a" * 100

HEADERS: dict[str, list[dict[str, str]]] = {
    "tste": [
        {"X-TSTE-Role": role, "X-TSTE-Actor": "p-a"} for role in ("member", "pl", "admin", "tno_hr")
    ],
    "tci": [
        {"X-TCI-Role": role, "X-TCI-Actor": "member-demo-01"} for role in ("member", "pl", "admin")
    ],
    "dfi": [
        {"X-DFI-Role": role, "X-DFI-Actor": "m-requester"} for role in ("member", "pl", "admin")
    ],
    "journal": [{"X-Journal-Role": "member", "X-Journal-Actor": "member-demo-01"}],
    "growth": [{"X-Growth-Role": "member", "X-Growth-Actor": "member-demo-01"}],
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    settings = ApiSettings(
        environment=ApiEnvironment.TEST,
        tste_v3_scenarios=True,
        tste_capability_graph=True,
        tste_review_cycles=True,
        dfi=True,
        dfi_analytics=True,
        tci=True,
        journal=True,
        growth=True,
    )
    app = create_app(
        settings=settings, session_factory=sessionmaker(engine, expire_on_commit=False)
    )
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    engine.dispose()


def test_a_too_long_id_in_any_path_is_never_a_server_error(client: TestClient) -> None:
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    called = 0
    failures: list[str] = []
    for path, operations in paths.items():
        if "{" not in path:
            continue
        context = path.split("/")[3]
        url = re.sub(r"\{[^}]+\}", LONG, path)
        for headers in HEADERS.get(context, [{"X-Network-Compass-Persona": "P001"}]):
            for method in operations:
                response = client.request(
                    method.upper(), url, headers=headers, json=None if method == "get" else {}
                )
                called += 1
                if response.status_code >= 500:
                    failures.append(f"{response.status_code} {method.upper()} {path} {headers}")
    assert called > 100
    assert failures == []


@pytest.mark.parametrize(
    ("url", "headers"),
    [
        (f"/api/v1/tste/scenarios/{LONG}", {"X-TSTE-Role": "pl"}),
        (f"/api/v1/tste/datasets/{LONG}/overview", {"X-TSTE-Role": "pl"}),
        (
            f"/api/v1/tci/projects/{LONG}/brief",
            {"X-TCI-Role": "member", "X-TCI-Actor": "member-demo-01"},
        ),
        (f"/api/v1/dfi/requests/{LONG}", {"X-DFI-Role": "pl", "X-DFI-Actor": "m-requester"}),
        (
            f"/api/v1/dfi/requests/{LONG}/history",
            {"X-DFI-Role": "pl", "X-DFI-Actor": "m-requester"},
        ),
    ],
)
def test_a_too_long_id_is_an_invalid_request_that_repeats_nothing(
    client: TestClient, url: str, headers: dict[str, str]
) -> None:
    response = client.get(url, headers=headers)
    assert response.status_code == 422
    assert LONG not in response.text

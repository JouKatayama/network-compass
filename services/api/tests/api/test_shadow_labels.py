"""FR-TCI-03.5, FR-GRW-04.3: every member-facing answer says it is synthetic and in Shadow Mode.

The feedback list of TCI and the views and exports of the Journal and the Growth Studio used to be
the only ones without the labels the other answers carry.
"""

from fastapi.testclient import TestClient

from tests.growth import support as growth
from tests.journal import support as journal
from tests.tci.test_api import make_client as tci_client
from tests.tci.test_api import who


def _labelled(data: dict[str, object]) -> None:
    assert data["dataClass"] == "synthetic"
    assert data["mode"] == "shadow"
    assert "Shadow Mode" in str(data["disclaimer"])


def test_the_tci_feedback_list_carries_the_labels() -> None:
    client: TestClient = next(tci_client())
    response = client.get("/api/v1/tci/projects/project-demo-a/feedback", headers=who())
    assert response.status_code == 200
    _labelled(response.json())


def test_the_journal_list_and_export_carry_the_labels() -> None:
    client: TestClient = next(journal.make_client())
    for path in ("/me/entries", "/me/export"):
        response = client.get(f"{journal.BASE}{path}", headers=journal.ME)
        assert response.status_code == 200, path
        _labelled(response.json())


def test_the_growth_view_and_export_carry_the_labels() -> None:
    client: TestClient = next(growth.make_client())
    for path in ("/me/profile", "/me/export"):
        response = client.get(f"{growth.BASE}{path}", headers=growth.ME)
        assert response.status_code == 200, path
        _labelled(response.json())

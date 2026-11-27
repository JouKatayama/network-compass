"""The TCI switch and identity settings: off by default, never demo in production."""

import pytest

from app.settings import ApiEnvironment, ApiSettings

KEYS = (
    "NETWORK_COMPASS_TCI",
    "NETWORK_COMPASS_TCI_AUTH",
    "NETWORK_COMPASS_TCI_ROLE_MAP",
    "NETWORK_COMPASS_ENVIRONMENT",
)


def settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> ApiSettings:
    for key in KEYS:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return ApiSettings.from_environment()


def test_tci_is_off_and_has_no_identity_method_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    s = settings(monkeypatch)
    assert (s.tci, s.tci_auth, s.tci_role_map) == (False, None, ())


@pytest.mark.parametrize("value", ["1", "true", "YES", " on "])
def test_the_switch_reads_the_usual_spellings(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    assert settings(monkeypatch, NETWORK_COMPASS_TCI=value).tci is True


@pytest.mark.parametrize("value", ["", "0", "no", "off", "maybe"])
def test_anything_else_leaves_it_off(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    assert settings(monkeypatch, NETWORK_COMPASS_TCI=value).tci is False


def test_the_demo_identity_cannot_be_chosen_for_production(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        settings(
            monkeypatch,
            NETWORK_COMPASS_ENVIRONMENT="production",
            NETWORK_COMPASS_TCI_AUTH="demo",
        )


def test_an_unknown_identity_method_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        settings(monkeypatch, NETWORK_COMPASS_TCI_AUTH="magic")


def test_oidc_can_be_chosen_and_groups_are_mapped_to_roles(monkeypatch: pytest.MonkeyPatch) -> None:
    s = settings(
        monkeypatch,
        NETWORK_COMPASS_TCI_AUTH="oidc",
        NETWORK_COMPASS_TCI_ROLE_MAP="grp-members=member,grp-audit=admin",
    )
    assert s.tci_auth == "oidc"
    assert dict(s.tci_role_map) == {"grp-members": "member", "grp-audit": "admin"}
    assert s.environment is ApiEnvironment.DEVELOPMENT


def test_turning_tci_on_turns_nothing_else_on(monkeypatch: pytest.MonkeyPatch) -> None:
    on = settings(monkeypatch, NETWORK_COMPASS_TCI="1")
    off = settings(monkeypatch)
    assert on.tci is True
    assert (on.tste_v3_scenarios, on.tste_capability_graph, on.dfi, on.dfi_analytics) == (
        off.tste_v3_scenarios,
        off.tste_capability_graph,
        off.dfi,
        off.dfi_analytics,
    )
    assert (on.tste_v3_scenarios, on.dfi) == (False, False)

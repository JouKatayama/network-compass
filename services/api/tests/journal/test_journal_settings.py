"""The journal switch and identity settings: off by default, never demo in production."""

import pytest

from app.settings import ApiSettings

KEYS = (
    "NETWORK_COMPASS_JOURNAL",
    "NETWORK_COMPASS_JOURNAL_AUTH",
    "NETWORK_COMPASS_JOURNAL_ROLE_MAP",
    "NETWORK_COMPASS_ENVIRONMENT",
)


def settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> ApiSettings:
    for key in KEYS:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return ApiSettings.from_environment()


def test_it_is_off_and_has_no_identity_method_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    s = settings(monkeypatch)
    assert (s.journal, s.journal_auth, s.journal_role_map) == (False, None, ())


@pytest.mark.parametrize(
    ("value", "on"), [("1", True), ("YES", True), ("off", False), ("x", False)]
)
def test_the_switch_reads_the_usual_spellings(
    monkeypatch: pytest.MonkeyPatch, value: str, on: bool
) -> None:
    assert settings(monkeypatch, NETWORK_COMPASS_JOURNAL=value).journal is on


def test_the_demo_identity_cannot_be_chosen_for_production(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        settings(
            monkeypatch,
            NETWORK_COMPASS_ENVIRONMENT="production",
            NETWORK_COMPASS_JOURNAL_AUTH="demo",
        )


def test_an_unknown_method_or_a_bad_role_map_stops_the_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError):
        settings(monkeypatch, NETWORK_COMPASS_JOURNAL_AUTH="magic")
    with pytest.raises(ValueError):
        settings(monkeypatch, NETWORK_COMPASS_JOURNAL_ROLE_MAP="nogroup")

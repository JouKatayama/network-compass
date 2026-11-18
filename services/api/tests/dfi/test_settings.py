"""The analysis settings: a separate switch, and a minimum cell size that is never invented."""

import pytest

from app.settings import ApiSettings


def settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> ApiSettings:
    for key in (
        "NETWORK_COMPASS_DFI",
        "NETWORK_COMPASS_DFI_ANALYTICS",
        "NETWORK_COMPASS_DFI_MIN_CELL",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return ApiSettings.from_environment()


def test_everything_is_off_and_the_minimum_unset_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    s = settings(monkeypatch)
    assert (s.dfi, s.dfi_analytics, s.dfi_min_cell) == (False, False, None)


def test_the_analysis_has_its_own_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    assert settings(monkeypatch, NETWORK_COMPASS_DFI="1").dfi_analytics is False
    assert settings(monkeypatch, NETWORK_COMPASS_DFI_ANALYTICS="yes").dfi_analytics is True


def test_a_minimum_is_read_only_when_given(monkeypatch: pytest.MonkeyPatch) -> None:
    assert settings(monkeypatch, NETWORK_COMPASS_DFI_MIN_CELL="5").dfi_min_cell == 5
    assert settings(monkeypatch, NETWORK_COMPASS_DFI_MIN_CELL="  ").dfi_min_cell is None


@pytest.mark.parametrize("bad", ["1", "0", "-2", "five", "2.5"])
def test_a_minimum_that_hides_nobody_or_is_not_a_number_stops_the_start(
    monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    with pytest.raises(ValueError):
        settings(monkeypatch, NETWORK_COMPASS_DFI_MIN_CELL=bad)

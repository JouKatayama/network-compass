"""NFR-SEC-18: a refused request never repeats what was sent."""

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.api.errors import safe_detail


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hours: int


def _validation_error() -> ValidationError:
    with pytest.raises(ValidationError) as caught:
        _Strict.model_validate({"hours": "private-note-123", "secret": "private-note-456"})
    return caught.value


def test_a_validation_error_is_replaced_by_a_fixed_sentence() -> None:
    error = _validation_error()
    assert "private-note" in str(error)  # pydantic repeats the input
    assert safe_detail(error) == "The request is not valid."


def test_a_validation_error_is_caught_as_a_value_error_and_still_hidden() -> None:
    error: ValueError = _validation_error()
    assert "private-note" not in safe_detail(error)


def test_a_sentence_written_in_the_domain_is_kept_and_cut_short() -> None:
    assert safe_detail(ValueError("not allowed time slots")) == "not allowed time slots"
    assert len(safe_detail(ValueError("x" * 500))) == 200

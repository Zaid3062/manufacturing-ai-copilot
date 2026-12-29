"""Validate Pydantic request/response contracts before APIs use them."""

import pytest
from pydantic import ValidationError

from app.models.schemas import ChatRequest, Recommendation


def test_chat_request_accepts_realistic_machine_question() -> None:
    request = ChatRequest(machine_id="M-102", question="  Why is this machine overheating? ")

    assert request.machine_id == "M-102"
    assert request.question == "Why is this machine overheating?"


@pytest.mark.parametrize("bad_id", ["102", "M-ABC", "M-1024", "m-102"])
def test_chat_request_rejects_invalid_machine_ids(bad_id: str) -> None:
    with pytest.raises(ValidationError):
        ChatRequest(machine_id=bad_id, question="Inspect coolant pump")


def test_chat_request_rejects_blank_questions() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(machine_id="M-102", question="   ")


def test_recommendation_has_isolated_mutable_list_defaults() -> None:
    first = Recommendation(machine_id="M-102", severity="UNKNOWN", summary="Needs evidence")
    second = Recommendation(machine_id="M-101", severity="UNKNOWN", summary="Needs evidence")
    first.possible_causes.append("Synthetic test cause")

    assert second.possible_causes == []

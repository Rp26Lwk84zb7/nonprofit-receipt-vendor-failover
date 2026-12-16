import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.receipt_service import DonorReceiptRequest, Receipt, create_receipt
from src.receipt_service import InfraiError, set_routing_preference
import pytest
import requests


class RoutingSession:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return next(self.responses)


def routing_response(status, payload, headers=None):
    import json

    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(payload).encode()
    response.headers.update(headers or {})
    return response


def test_routing_retries_error_envelopes_with_same_idempotency_key(monkeypatch):
    sleeps = []
    monkeypatch.setattr("src.receipt_service.time.sleep", sleeps.append)
    session = RoutingSession([
        routing_response(429, {"ok": False, "error": {"code": "RATE_LIMITED"}}, {"Retry-After": "3"}),
        routing_response(429, {"ok": False, "error": {"code": "RATE_LIMITED"}}),
        routing_response(200, {"ok": True, "data": {"saved": True}}),
    ])

    assert set_routing_preference("test-key", session=session) == {"saved": True}
    assert sleeps == [3.0, 2]
    assert len(session.calls) == 3
    assert all(call == session.calls[0] for call in session.calls)


def test_routing_retry_exhaustion(monkeypatch):
    monkeypatch.setattr("src.receipt_service.time.sleep", lambda _: None)
    session = RoutingSession([
        routing_response(429, {"ok": False, "error": {"code": "RATE_LIMITED"}})
        for _ in range(3)
    ])

    with pytest.raises(InfraiError) as caught:
        set_routing_preference("test-key", session=session)
    assert caught.value.code == "RATE_LIMITED"
    assert caught.value.status == 429
    assert len(session.calls) == 3


class FakeChat:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def create_message(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "Thank you for helping provide school meals."


def test_positive_gift_becomes_campaign_receipt() -> None:
    chat = FakeChat()
    request = DonorReceiptRequest("Mina Chen", "mina@example.org", 35.0, "School meals")

    receipt = create_receipt(request, chat)

    assert isinstance(receipt, Receipt)
    assert receipt.amount_usd == 35.0
    assert receipt.campaign == "School meals"
    assert "School meals" in chat.prompts[0]


def test_non_positive_gift_is_rejected_before_model_call() -> None:
    try:
        DonorReceiptRequest("Mina Chen", "mina@example.org", 0, "School meals")
    except ValueError as error:
        assert str(error) == "amount_usd must be positive"
    else:
        raise AssertionError("expected the receipt boundary to reject a zero gift")

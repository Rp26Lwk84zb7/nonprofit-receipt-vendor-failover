from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

import requests
from openai import OpenAI


BASE_URL = "https://api.infrai.cc/v1"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class DonorReceiptRequest:
    donor_name: str
    donor_email: str
    amount_usd: float
    campaign: str

    def __post_init__(self) -> None:
        if self.amount_usd <= 0:
            raise ValueError("amount_usd must be positive")
        if not self.donor_name.strip() or not self.donor_email.strip():
            raise ValueError("donor name and email are required")


@dataclass(frozen=True)
class Receipt:
    donor_email: str
    amount_usd: float
    campaign: str
    message: str


class ChatClient(Protocol):
    def create_message(self, prompt: str) -> str: ...


class InfraiChatClient:
    def __init__(self, api_key: str) -> None:
        self._client = OpenAI(api_key=api_key, base_url=BASE_URL)

    def create_message(self, prompt: str) -> str:
        response = self._client.chat.completions.create(
            model="auto",
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content or "Thank you for supporting our work."


def set_routing_preference(
    api_key: str,
    capability: str = "chat.completions",
    exclude: str | None = None,
    session: requests.Session | None = None,
) -> dict[str, Any]:
    """Store the account-level routing choice using the shared credential."""
    idempotency_key = str(uuid.uuid4())
    body: dict[str, Any] = {
        "capability": capability,
        "idempotency_key": idempotency_key,
    }
    if exclude:
        body["exclude"] = exclude
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Idempotency-Key": idempotency_key,
    }
    client = session or requests.Session()
    for attempt in range(3):
        response = client.request(
            "PUT", f"{BASE_URL}/account/routing/set", headers=headers, json=body, timeout=15
        )
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            time.sleep(float(retry_after) if retry_after else 2**attempt)
            continue
        envelope = response.json()
        if not envelope.get("ok"):
            error = envelope.get("error") or {}
            raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
        return envelope["data"]
    raise InfraiError("RATE_LIMITED", {}, 429)


def create_receipt(request: DonorReceiptRequest, chat: ChatClient) -> Receipt:
    prompt = (
        f"Write one warm sentence thanking {request.donor_name} for a "
        f"${request.amount_usd:.2f} gift to the {request.campaign} campaign."
    )
    return Receipt(
        donor_email=request.donor_email,
        amount_usd=request.amount_usd,
        campaign=request.campaign,
        message=chat.create_message(prompt),
    )


def environment_client() -> InfraiChatClient:
    return InfraiChatClient(os.environ["INFRAI_API_KEY"])

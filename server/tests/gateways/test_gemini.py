"""Client de résumé : lecture de la réponse et sens des refus."""

import asyncio
import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.domain.reports import WrittenReport
from app.gateways.gemini import (
    GeminiGateway,
    WritingBusyError,
    WritingError,
    WritingNotConfiguredError,
)


def write(settings: Settings, response: httpx.Response, key: str = "cle") -> WrittenReport:
    configured = settings.model_copy(update={"gemini_api_key": SecretStr(key)})

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == key
        assert key not in str(request.url)
        body = json.loads(await request.aread())
        assert body["contents"][0]["parts"][0]["text"] == "Paroles"
        return response

    async def run() -> WrittenReport:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await GeminiGateway(configured, client).write("Paroles")

    return asyncio.run(run())


def _answer(text: str, reason: str = "STOP") -> httpx.Response:
    parts: list[dict[str, Any]] = [{"text": "Réflexion", "thought": True}, {"text": text}]
    candidate = {"content": {"parts": parts}, "finishReason": reason}
    return httpx.Response(200, json={"candidates": [candidate]})


def test_the_report_is_read(settings: Settings) -> None:
    answer = json.dumps({"title": " La crypte ", "body": "## Scène\n\nTexte"})

    assert write(settings, _answer(answer)) == WrittenReport("La crypte", "## Scène\n\nTexte")


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(403), WritingNotConfiguredError),
        (httpx.Response(400, text="API_KEY_INVALID"), WritingNotConfiguredError),
        (httpx.Response(429), WritingBusyError),
        (httpx.Response(400), WritingError),
        (httpx.Response(503), WritingError),
        (httpx.Response(200, json={"promptFeedback": {}}), WritingError),
        (_answer('{"title": "La cr', "MAX_TOKENS"), WritingError),
        (_answer('{"title": "", "body": ""}'), WritingError),
    ],
)
def test_refusals(settings: Settings, response: httpx.Response, error: type[Exception]) -> None:
    with pytest.raises(WritingError) as raised:
        write(settings, response)
    assert raised.type is error


def test_missing_key(settings: Settings) -> None:
    with pytest.raises(WritingNotConfiguredError):
        write(settings, httpx.Response(200), key="")

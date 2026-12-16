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


def write(settings: Settings, *responses: httpx.Response, key: str = "cle") -> WrittenReport:
    """Demande un récit ; les réponses sont servies dans l'ordre, la dernière est répétée."""
    configured = settings.model_copy(update={"gemini_api_key": SecretStr(key)})

    waiting = list(responses)

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == key
        assert key not in str(request.url)
        return waiting.pop(0) if len(waiting) > 1 else waiting[0]

    async def run() -> WrittenReport:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await GeminiGateway(configured, client).write("Paroles")

    return asyncio.run(run())


def _answer(text: str, reason: str = "STOP") -> httpx.Response:
    parts: list[dict[str, Any]] = [{"text": "Réflexion", "thought": True}, {"text": text}]
    candidate = {"content": {"parts": parts}, "finishReason": reason}
    return httpx.Response(200, json={"candidates": [candidate]})


def _names(*names: str) -> httpx.Response:
    return _json({"names": [{"name": name, "variants": [], "role": ""} for name in names]})


def _story(*paragraphs: str) -> httpx.Response:
    return _json({"events": [], "paragraphs": list(paragraphs)})


def _json(answer: dict[str, Any]) -> httpx.Response:
    return _answer(json.dumps(answer))


def test_the_story_is_read(settings: Settings) -> None:
    title = _json({"title": " La crypte ", "brief": " Isaac\n entre. "})

    written = write(settings, _names(), _story("## Scène", " Texte ", ""), title)

    assert written == WrittenReport("La crypte", "## En bref\n\nIsaac entre.\n\n## Scène\n\nTexte")


def test_a_game_without_story(settings: Settings) -> None:
    assert write(settings, _names(), _story()).body == "L'histoire n'a pas commencé."


def test_each_part_follows_the_story_already_written(settings: Settings) -> None:
    configured = settings.model_copy(update={"gemini_api_key": SecretStr("cle")})
    asked: list[str] = []
    answers = [
        _names("Isaac"),
        _story("Isaac entre."),
        _story("Isaac sort."),
        _json({"title": "La crypte", "brief": ""}),
    ]

    async def handler(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(await request.aread())["contents"][0]["parts"][0]["text"])
        return answers[len(asked) - 1]

    async def run() -> WrittenReport:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            document = "\n\n".join(["A" * 30_000, "B" * 30_000])
            return await GeminiGateway(configured, client).write(document)

    assert asyncio.run(run()).body == "Isaac entre.\n\nIsaac sort."
    assert "AAA" in asked[1]
    assert "BBB" not in asked[1]
    assert "BBB" in asked[2]
    assert "AAA" not in asked[2]
    assert "Isaac entre." in asked[2]
    assert "Isaac" in asked[1]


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
        (_answer("[]"), WritingError),
    ],
)
def test_refusals(settings: Settings, response: httpx.Response, error: type[Exception]) -> None:
    with pytest.raises(WritingError) as raised:
        write(settings, response)
    assert raised.type is error


def test_a_busy_model_is_replaced_by_the_next_one(settings: Settings) -> None:
    configured = settings.model_copy(update={"gemini_api_key": SecretStr("cle")})
    asked: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        if len(asked) == 1:
            raise httpx.ReadTimeout("", request=request)
        if len(asked) == 2:
            return httpx.Response(503)
        return _answer('{"names": [], "paragraphs": ["Texte"], "title": "La crypte"}')

    async def run() -> WrittenReport:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await GeminiGateway(configured, client).write("Paroles")

    assert asyncio.run(run()) == WrittenReport("La crypte", "Texte")
    assert len(set(asked[:3])) == 3


def test_missing_key(settings: Settings) -> None:
    with pytest.raises(WritingNotConfiguredError):
        write(settings, httpx.Response(200), key="")

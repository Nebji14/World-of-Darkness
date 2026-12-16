"""Transcription par Gemini : phrases datées, silence et sens des refus."""

import asyncio
import json
from datetime import timedelta
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.domain.speech import Segment
from app.gateways.gemini_speech import GeminiSpeechGateway
from app.gateways.transcription import (
    ClipRefusedError,
    TranscriptionBusyError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
)


def transcribe(settings: Settings, response: httpx.Response, key: str = "cle") -> list[Segment]:
    configured = settings.model_copy(update={"gemini_api_key": SecretStr(key)})

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-goog-api-key"] == key
        config = json.loads(await request.aread())["generationConfig"]
        assert config["audioTranscriptionConfig"]["customVocabulary"] == [
            "Isaac Dufour",
            "Isaac",
            "Dufour",
        ]
        return response

    async def run() -> list[Segment]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await GeminiSpeechGateway(configured, client).transcribe(
                b"RIFF", ["Isaac Dufour"]
            )

    return asyncio.run(run())


def _answer(candidate: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", **candidate}]})


def test_words_become_dated_sentences(settings: Settings) -> None:
    words = [
        {"word": "J'entre.", "endOffset": "0.8s"},
        {"word": "Et", "startOffset": "9.150s"},
        {"word": "toi", "startOffset": "9.4s"},
    ]
    part = {"text": "…", "audioTranscription": {"words": words}}

    result = transcribe(settings, _answer({"content": {"parts": [part]}}))

    assert result == [
        Segment(timedelta(), "J'entre."),
        Segment(timedelta(seconds=9.15), "Et toi"),
    ]


def test_a_silence_gives_nothing(settings: Settings) -> None:
    assert transcribe(settings, _answer({})) == []


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(403), TranscriptionNotConfiguredError),
        (httpx.Response(400, text="API_KEY_INVALID"), TranscriptionNotConfiguredError),
        (httpx.Response(429), TranscriptionBusyError),
        (httpx.Response(400), ClipRefusedError),
        (httpx.Response(503), TranscriptionError),
        (httpx.Response(200, json={}), TranscriptionError),
        (_answer({"finishReason": "MAX_TOKENS"}), TranscriptionError),
        (_answer({"content": {"parts": [{"text": "sans mots"}]}}), TranscriptionError),
    ],
)
def test_refusals(settings: Settings, response: httpx.Response, error: type[Exception]) -> None:
    with pytest.raises(TranscriptionError) as raised:
        transcribe(settings, response)
    assert raised.type is error


def test_missing_key(settings: Settings) -> None:
    with pytest.raises(TranscriptionNotConfiguredError):
        transcribe(settings, httpx.Response(200), key="")

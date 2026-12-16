"""Client de transcription : lecture des phrases et sens des refus."""

import asyncio
from datetime import timedelta

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.domain.speech import Segment
from app.gateways.groq import GroqGateway
from app.gateways.transcription import (
    ClipRefusedError,
    TranscriptionBusyError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
)


def transcribe(settings: Settings, response: httpx.Response, key: str = "cle") -> list[Segment]:
    configured = settings.model_copy(update={"groq_api_key": SecretStr(key)})

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == f"Bearer {key}"
        assert b"Isaac" in await request.aread()
        return response

    async def run() -> list[Segment]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await GroqGateway(configured, client).transcribe(b"RIFF", ["Isaac"])

    return asyncio.run(run())


def test_sentences_are_read(settings: Settings) -> None:
    item = {"start": 1.5, "text": " Bonsoir", "no_speech_prob": 0.1, "avg_logprob": -0.2}

    result = transcribe(settings, httpx.Response(200, json={"segments": [item]}))

    assert result == [Segment(timedelta(seconds=1.5), " Bonsoir", 0.1, -0.2)]


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, TranscriptionNotConfiguredError),
        (429, TranscriptionBusyError),
        (400, ClipRefusedError),
        (500, TranscriptionError),
    ],
)
def test_refusals(settings: Settings, status: int, error: type[Exception]) -> None:
    with pytest.raises(error) as raised:
        transcribe(settings, httpx.Response(status))
    assert raised.type is error


def test_unreadable_answer(settings: Settings) -> None:
    with pytest.raises(TranscriptionError):
        transcribe(settings, httpx.Response(200, json={"text": "Bonsoir"}))


def test_missing_key(settings: Settings) -> None:
    with pytest.raises(TranscriptionNotConfiguredError):
        transcribe(settings, httpx.Response(200), key="")

"""Enregistrement : pause du MJ, réception et transcription des extraits."""

from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from httpx import Response

from app.gateways.transcription import (
    ClipRefusedError,
    TranscriptionBusyError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
)
from tests.api.helpers import Actor, error_code, game_master, player
from tests.conftest import TestContext

CURRENT = "/api/games/current"
RECORDING = f"{CURRENT}/recording"
AUDIO = b"RIFF\x00\x00\x00\x00WAVEfmt "


def _start(gm: Actor) -> str:
    gm.request("POST", CURRENT)
    return str(gm.request("GET", CURRENT).json()["game"]["id"])


def _send(
    actor: Actor,
    game_id: str,
    clip_id: UUID | None = None,
    audio: bytes = AUDIO,
    piece: str = "0:0",
) -> Response:
    path = f"/api/games/{game_id}/clips/{clip_id or uuid4()}"
    return actor.request("POST", path, params={"piece": piece}, content=audio)


def test_a_clip_becomes_dated_text_of_its_speaker(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    game_id = _start(gm)
    ctx.now.advance(1)
    clip_id = uuid4()

    assert _send(lea, game_id, clip_id, piece="0:12000").status_code == 204
    # Réponse perdue : le navigateur renvoie le même extrait.
    assert _send(lea, game_id, clip_id, piece="0:20000").status_code == 204

    ((speaker, lines),) = ctx.speech.clips.values()
    assert speaker == lea.account_id
    assert [(line.spoken_at, line.text) for line in lines] == [
        (ctx.now() - timedelta(seconds=12), "La crypte est ouverte.")
    ]


def test_the_gm_pauses_and_resumes(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    game_id = _start(gm)

    assert gm.request("PUT", RECORDING, json={"paused": True}).status_code == 204
    assert lea.request("GET", CURRENT).json()["game"]["recording_paused"] is True
    ctx.now.advance(1)
    assert _send(lea, game_id).status_code == 204
    assert ctx.speech.clips == {}

    gm.request("PUT", RECORDING, json={"paused": False})
    assert lea.request("GET", CURRENT).json()["game"]["recording_paused"] is False
    _send(lea, game_id)
    assert len(ctx.speech.clips) == 1


def test_a_new_game_records_even_after_a_paused_one(ctx: TestContext) -> None:
    gm = game_master(ctx)
    _start(gm)
    gm.request("PUT", RECORDING, json={"paused": True})
    gm.request("DELETE", CURRENT)

    _start(gm)

    assert gm.request("GET", CURRENT).json()["game"]["recording_paused"] is False


def test_players_cannot_pause(ctx: TestContext) -> None:
    _start(game_master(ctx))

    response = player(ctx, "lea.vale").request("PUT", RECORDING, json={"paused": True})

    assert error_code(response) == "forbidden"


def test_last_words_arrive_after_the_end(ctx: TestContext) -> None:
    gm = game_master(ctx)
    game_id = _start(gm)
    ctx.now.advance(10)
    gm.request("DELETE", CURRENT)
    ctx.now.advance(1)

    assert _send(gm, game_id, piece="0:70000").status_code == 204
    assert len(ctx.speech.clips) == 1

    ctx.now.advance(60)
    late = _send(gm, game_id)
    assert (late.status_code, error_code(late)) == (409, "recording_closed")


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (TranscriptionNotConfiguredError(), 503, "transcription_not_configured"),
        (TranscriptionBusyError(), 429, "rate_limited"),
        (ClipRefusedError(), 422, "validation_error"),
        (TranscriptionError(), 503, "service_unavailable"),
    ],
)
def test_failures_tell_whether_to_retry(
    ctx: TestContext, failure: Exception, status: int, code: str
) -> None:
    gm = game_master(ctx)
    game_id = _start(gm)
    ctx.transcriber.failure = failure

    response = _send(gm, game_id)

    assert (response.status_code, error_code(response)) == (status, code)


def test_invalid_clips_are_refused(ctx: TestContext) -> None:
    gm = game_master(ctx)
    game_id = _start(gm)

    assert _send(gm, game_id, audio=b"OggS").status_code == 422
    assert _send(gm, game_id, piece="abc").status_code == 422
    assert _send(gm, game_id, audio=AUDIO + b"0" * 4_500_000).status_code == 413
    assert _send(gm, str(uuid4())).status_code == 404
    ctx.client.cookies.clear()
    assert ctx.client.post(f"/api/games/{game_id}/clips/{uuid4()}?piece=0:0").status_code == 401
    assert ctx.transcriber.names == []

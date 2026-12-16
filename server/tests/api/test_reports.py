"""Historique des parties : résumé automatique, correction, PDF et droits."""

import time
from typing import Any
from uuid import uuid4

import pytest

from app.gateways.gemini import WritingBusyError, WritingError, WritingNotConfiguredError
from tests.api.helpers import Actor, error_code, game_master, player
from tests.conftest import TestContext

CURRENT = "/api/games/current"
HISTORY = "/api/game-reports"
FOLDERS = "/api/game-folders"
AUDIO = b"RIFF\x00\x00\x00\x00WAVEfmt "


def _play(ctx: TestContext, gm: Actor, speaker: Actor | None) -> str:
    """Joue une partie d'une heure et retourne son identifiant."""
    gm.request("POST", CURRENT)
    game_id = str(gm.request("GET", CURRENT).json()["game"]["id"])
    ctx.now.advance(60)
    if speaker is not None:
        path = f"/api/games/{game_id}/clips/{uuid4()}"
        speaker.request("POST", path, params={"piece": "0:0"}, content=AUDIO)
    assert gm.request("DELETE", CURRENT).status_code == 204
    return game_id


def _settled(gm: Actor, game_id: str) -> dict[str, Any]:
    """Attend la fin de la rédaction, menée en arrière-plan."""
    for _ in range(200):
        details: dict[str, Any] = gm.request("GET", f"{HISTORY}/{game_id}").json()
        if details["status"] != "writing":
            return details
        time.sleep(0.01)
    raise AssertionError("Résumé jamais terminé")


def test_stopping_a_game_writes_its_report(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    game_id = _play(ctx, gm, lea)

    details = _settled(gm, game_id)

    assert (details["status"], details["title"]) == ("ready", "La crypte")
    assert "La crypte est ouverte." in ctx.writer.received[0]
    (listed,) = gm.request("GET", HISTORY).json()
    assert (listed["id"], listed["title"]) == (game_id, "La crypte")


def test_a_silent_game_is_not_sent(ctx: TestContext) -> None:
    gm = game_master(ctx)

    details = _settled(gm, _play(ctx, gm, None))

    assert details["status"] == "empty"
    assert ctx.writer.received == []


def test_a_passing_failure_is_retried(ctx: TestContext) -> None:
    gm = game_master(ctx)
    ctx.writer.failures = [WritingError()]

    assert _settled(gm, _play(ctx, gm, gm))["status"] == "ready"


@pytest.mark.parametrize(
    ("failures", "reason"),
    [
        ([WritingNotConfiguredError()], "not_configured"),
        ([WritingBusyError(), WritingBusyError()], "busy"),
        ([WritingError(), WritingError()], "unavailable"),
    ],
)
def test_a_failed_report_can_be_asked_again(
    ctx: TestContext, failures: list[Exception], reason: str
) -> None:
    gm = game_master(ctx)
    ctx.writer.failures = failures
    game_id = _play(ctx, gm, gm)

    failed = _settled(gm, game_id)
    assert (failed["status"], failed["failure"]) == ("failed", reason)
    assert gm.request("GET", f"{HISTORY}/{game_id}/pdf").status_code == 404

    assert gm.request("POST", f"{HISTORY}/{game_id}/summary").status_code == 204
    assert _settled(gm, game_id)["status"] == "ready"


def test_the_gm_corrects_the_report(ctx: TestContext) -> None:
    gm = game_master(ctx)
    game_id = _play(ctx, gm, gm)
    revision = _settled(gm, game_id)["revision"]
    change = {"title": "La tombe", "body": "Texte corrigé.", "revision": revision}

    assert gm.request("PUT", f"{HISTORY}/{game_id}", json=change).status_code == 204
    details = gm.request("GET", f"{HISTORY}/{game_id}").json()
    assert (details["title"], details["body"]) == ("La tombe", "Texte corrigé.")

    # Une autre fenêtre, restée sur l'ancien texte, n'écrase pas la correction.
    late = gm.request("PUT", f"{HISTORY}/{game_id}", json=change)
    assert (late.status_code, error_code(late)) == (409, "edit_conflict")
    empty = gm.request("PUT", f"{HISTORY}/{game_id}", json={**change, "body": "  "})
    assert empty.status_code == 422


def test_the_report_becomes_a_pdf(ctx: TestContext) -> None:
    gm = game_master(ctx)
    game_id = _play(ctx, gm, gm)
    _settled(gm, game_id)

    response = gm.request("GET", f"{HISTORY}/{game_id}/pdf")

    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_the_gm_deletes_a_finished_game(ctx: TestContext) -> None:
    gm = game_master(ctx)
    game_id = _play(ctx, gm, gm)
    _settled(gm, game_id)

    assert gm.request("DELETE", f"{HISTORY}/{game_id}").status_code == 204
    assert gm.request("GET", HISTORY).json() == []
    assert gm.request("DELETE", f"{HISTORY}/{game_id}").status_code == 404


def test_a_running_game_is_not_in_the_history(ctx: TestContext) -> None:
    gm = game_master(ctx)
    gm.request("POST", CURRENT)
    game_id = gm.request("GET", CURRENT).json()["game"]["id"]

    assert gm.request("GET", HISTORY).json() == []
    assert gm.request("DELETE", f"{HISTORY}/{game_id}").status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", ""),
        ("GET", "/{id}"),
        ("PUT", "/{id}"),
        ("DELETE", "/{id}"),
        ("POST", "/{id}/summary"),
        ("GET", "/{id}/pdf"),
        ("PUT", "/{id}/folder"),
    ],
)
def test_players_have_no_access(ctx: TestContext, method: str, path: str) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    target = HISTORY + path.format(id=_play(ctx, gm, gm))
    body: dict[str, Any] = {"json": {"title": "a", "body": "b", "revision": 1}}

    assert lea.request(method, target, **body).status_code == 403
    assert ctx.client.request(method, target, **body).status_code == 401


def test_the_gm_files_games_in_folders(ctx: TestContext) -> None:
    gm = game_master(ctx)
    game_id = _play(ctx, gm, None)
    filing = f"{HISTORY}/{game_id}/folder"
    folder = gm.request("POST", FOLDERS, json={"name": " Chapitre 1 "}).json()
    assert folder["name"] == "Chapitre 1"

    assert gm.request("PUT", filing, json={"folder_id": folder["id"]}).status_code == 204
    assert gm.request("GET", HISTORY).json()[0]["folder_id"] == folder["id"]
    renamed = gm.request("PATCH", f"{FOLDERS}/{folder['id']}", json={"name": "Prologue"})
    assert renamed.status_code == 204
    assert gm.request("GET", FOLDERS).json() == [{"id": folder["id"], "name": "Prologue"}]

    # La partie survit à son dossier.
    assert gm.request("DELETE", f"{FOLDERS}/{folder['id']}").status_code == 204
    assert gm.request("GET", HISTORY).json()[0]["folder_id"] is None
    assert gm.request("PUT", filing, json={"folder_id": folder["id"]}).status_code == 404
    assert gm.request("POST", FOLDERS, json={"name": "  "}).status_code == 422


def test_players_have_no_access_to_folders(ctx: TestContext) -> None:
    game_master(ctx)
    lea, path = player(ctx, "lea.vale"), f"{FOLDERS}/{uuid4()}"
    name = {"name": "Chapitre"}

    assert lea.request("GET", FOLDERS).status_code == 403
    assert lea.request("POST", FOLDERS, json=name).status_code == 403
    assert lea.request("PATCH", path, json=name).status_code == 403
    assert lea.request("DELETE", path).status_code == 403

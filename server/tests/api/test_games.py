"""Parties : démarrage et arrêt par le MJ, présence des joueurs, diffusion."""

from collections.abc import Callable, Iterator
from contextlib import ExitStack
from typing import Any

import pytest
from starlette.testclient import WebSocketTestSession

from tests.api.helpers import Actor, error_code, game_master, player
from tests.conftest import TestContext

CURRENT = "/api/games/current"
Connect = Callable[[Actor], WebSocketTestSession]


@pytest.fixture
def connect(ctx: TestContext) -> Iterator[Connect]:
    """Assoit des participants à la table, tous partis à la fin du test."""
    with ExitStack() as stack:

        def _open(actor: Actor) -> WebSocketTestSession:
            session = stack.enter_context(ctx.client.websocket_connect("/ws"))
            session.send_json({"type": "auth", "ticket": actor.ticket()})
            assert session.receive_json()["type"] == "table.state"
            return session

        yield _open


def _started_at(actor: Actor) -> Any:
    game = actor.request("GET", CURRENT).json()["game"]
    return None if game is None else game["started_at"]


def _passages(ctx: TestContext) -> list[tuple[float, float | None]]:
    """Passages de la dernière partie, en minutes depuis son début."""
    game = ctx.games.games[-1]

    def minutes(moment: Any) -> float:
        return float((moment - game.started_at).total_seconds() / 60)

    return [
        (minutes(p.arrived_at), None if p.left_at is None else minutes(p.left_at))
        for p in ctx.games.attendance.get(game.id, [])
    ]


def test_the_gm_starts_and_ends_a_game(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    assert _started_at(lea) is None

    assert gm.request("POST", CURRENT).status_code == 204
    assert _started_at(lea) == "2026-12-16T20:00:00Z"

    ctx.now.advance(180)
    assert gm.request("DELETE", CURRENT).status_code == 204
    assert _started_at(lea) is None
    assert ctx.games.games[0].ended_at == ctx.now()


def test_a_second_click_changes_nothing(ctx: TestContext) -> None:
    gm = game_master(ctx)
    gm.request("POST", CURRENT)
    ctx.now.advance(5)

    assert gm.request("POST", CURRENT).status_code == 204
    assert _started_at(gm) == "2026-12-16T20:00:00Z"
    gm.request("DELETE", CURRENT)
    assert gm.request("DELETE", CURRENT).status_code == 204
    assert len(ctx.games.games) == 1


@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_players_cannot_start_or_end_a_game(ctx: TestContext, method: str) -> None:
    response = player(ctx, "lea.vale").request(method, CURRENT)

    assert response.status_code == 403
    assert error_code(response) == "forbidden"


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_a_session_is_required(ctx: TestContext, method: str) -> None:
    assert ctx.client.request(method, CURRENT).status_code == 401


def test_everyone_is_told_when_a_game_starts_and_ends(ctx: TestContext, connect: Connect) -> None:
    gm = game_master(ctx)
    socket = connect(player(ctx, "lea.vale"))

    for method in ("POST", "DELETE"):
        gm.request(method, CURRENT)
        assert socket.receive_json() == {"type": "game.changed", "data": {}}


def test_attendance_follows_arrivals_and_departures(ctx: TestContext, connect: Connect) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    watcher = connect(gm)
    first = connect(lea)
    watcher.receive_json()
    gm.request("POST", CURRENT)
    watcher.receive_json()
    assert _passages(ctx) == [(0, None)]

    ctx.now.advance(30)
    first.close()
    watcher.receive_json()
    gm.request("GET", CURRENT)
    assert _passages(ctx) == [(0, 30)]

    # Un retour rapide prolonge le passage, un retour tardif en ouvre un autre.
    ctx.now.advance(1)
    second = connect(lea)
    gm.request("GET", CURRENT)
    assert _passages(ctx) == [(0, None)]
    second.close()
    watcher.receive_json()
    watcher.receive_json()
    gm.request("GET", CURRENT)
    ctx.now.advance(29)
    connect(lea)
    gm.request("GET", CURRENT)
    assert _passages(ctx) == [(0, 31), (60, None)]

    ctx.now.advance(60)
    gm.request("DELETE", CURRENT)
    assert _passages(ctx) == [(0, 31), (60, 120)]


def test_a_database_failure_does_not_close_the_table(ctx: TestContext, connect: Connect) -> None:
    ctx.games.broken = True
    socket = connect(player(ctx, "lea.vale"))
    ctx.games.broken = False

    game_master(ctx).request("POST", CURRENT)

    assert socket.receive_json()["type"] == "game.changed"
    assert _passages(ctx) == [(0, None)]

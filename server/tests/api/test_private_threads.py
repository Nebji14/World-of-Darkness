"""Routes des échanges privés : liste de ses conversations et voyant des non-lus."""

from uuid import UUID, uuid4

from tests.api.helpers import Actor, game_master, player
from tests.conftest import TestContext


def _whisper(author: Actor, to: UUID, body: str = "Entre nous.") -> int:
    response = author.request(
        "POST",
        "/api/chat/messages",
        json={
            "client_token": str(uuid4()),
            "body": body,
            "channel": "private",
            "recipient_id": str(to),
        },
    )
    assert response.status_code == 201
    position: int = response.json()["position"]
    return position


def _threads(viewer: Actor) -> list[tuple[str, int]]:
    response = viewer.request("GET", "/api/chat/private")
    assert response.status_code == 200
    return [(thread["peer_name"], thread["unread"]) for thread in response.json()]


def _read(viewer: Actor, peer: UUID, position: int) -> int:
    path = f"/api/chat/private/{peer}/read"
    return viewer.request("PUT", path, json={"position": position}).status_code


def test_threads_are_listed_latest_first_with_their_unread_count(ctx: TestContext) -> None:
    lea, tom, ana = player(ctx, "lea.vale"), player(ctx, "tom.marsh"), player(ctx, "ana.cole")
    _whisper(tom, lea.account_id)
    _whisper(tom, lea.account_id)
    _whisper(lea, ana.account_id)

    assert _threads(lea) == [("ana.cole", 0), ("tom.marsh", 2)]
    assert _threads(tom) == [("lea.vale", 0)]
    assert _threads(ana) == [("lea.vale", 1)]


def test_reading_turns_the_light_off_for_the_reader_only(ctx: TestContext) -> None:
    lea, tom = player(ctx, "lea.vale"), player(ctx, "tom.marsh")
    _whisper(lea, tom.account_id)
    first = _whisper(tom, lea.account_id)
    last = _whisper(tom, lea.account_id)

    assert _read(lea, tom.account_id, first) == 204
    assert _threads(lea) == [("tom.marsh", 1)]
    assert _read(lea, tom.account_id, last) == 204
    assert _read(lea, tom.account_id, first) == 204

    assert _threads(lea) == [("tom.marsh", 0)]
    assert _threads(tom) == [("lea.vale", 1)]


def test_reading_ahead_does_not_hide_the_next_message(ctx: TestContext) -> None:
    lea, tom = player(ctx, "lea.vale"), player(ctx, "tom.marsh")
    _whisper(tom, lea.account_id)

    assert _read(lea, tom.account_id, 10_000) == 204
    _whisper(tom, lea.account_id)

    assert _threads(lea) == [("tom.marsh", 1)]


def test_threads_stay_private_even_from_the_gm(ctx: TestContext) -> None:
    gm, lea, tom = game_master(ctx), player(ctx, "lea.vale"), player(ctx, "tom.marsh")
    _whisper(lea, tom.account_id)

    assert _threads(gm) == []
    assert ctx.client.get("/api/chat/private").status_code == 401

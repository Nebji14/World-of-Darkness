"""Jets : Volonté ajoutée après coup, Avantage surnaturel, PNJ simplifié et initiative."""

from typing import Any

from httpx import Response

from tests.api.helpers import Actor, error_code, game_master, player
from tests.api.test_characters import create
from tests.api.test_npcs import new_npc
from tests.conftest import TestContext


def _roll(actor: Actor, character: dict[str, Any], **fields: Any) -> Response:
    payload: dict[str, Any] = {"kind": "pool"} | fields
    payload |= {"character_id": character["id"], "sheet_id": character["sheets"][0]["id"]}
    return actor.request("POST", "/api/dice/rolls", json=payload)


def _add_willpower(actor: Actor, roll_id: str) -> Response:
    return actor.request("POST", f"/api/dice/rolls/{roll_id}/willpower")


def _parts(roll: dict[str, Any]) -> list[tuple[str, int]]:
    return [(part["key"], part["value"]) for part in roll["parts"]]


# --- Volonté après coup ---------------------------------------------------------------


def test_willpower_added_afterwards_rolls_three_dice_and_sums(ctx: TestContext) -> None:
    lea = player(ctx, "lea.vale")
    isaac = create(lea)
    before = isaac["sheets"][0]["willpower_current"]
    ctx.dice.faces = [8, 2, 3, 4, 5, 6, 9, 9, 1]
    first = _roll(lea, isaac, attribute="wits", second="investigation").json()
    assert first["successes"] == 1

    follow = _add_willpower(lea, first["id"])

    assert follow.status_code == 200, follow.text
    roll = follow.json()
    assert roll["kind"] == "willpower"
    assert _parts(roll) == [("willpower", 3)]
    assert roll["follows"] == first["id"]
    assert (roll["prior_successes"], roll["successes"]) == (1, 2)
    assert roll["outcome"] == "success"
    sheet = lea.request("GET", f"/api/characters/{isaac['id']}").json()["sheets"][0]
    assert sheet["willpower_current"] == before - 1
    body = lea.request("GET", "/api/chat/messages").json()["messages"][-1]["body"]
    assert body == "Isaac Thorne · Volonté +2 · total 3 réussites"


def test_willpower_is_added_once_and_by_the_roller_only(ctx: TestContext) -> None:
    lea, tom = player(ctx, "lea.vale"), player(ctx, "tom.marsh")
    isaac = create(lea)
    roll_id = _roll(lea, isaac, attribute="wits", second="investigation").json()["id"]

    assert _add_willpower(tom, roll_id).status_code in (403, 404)
    assert _add_willpower(lea, roll_id).status_code == 200
    assert _add_willpower(lea, roll_id).status_code == 404


def test_willpower_window_closes(ctx: TestContext) -> None:
    lea = player(ctx, "lea.vale")
    isaac = create(lea)
    roll_id = _roll(lea, isaac, attribute="wits", second="investigation").json()["id"]

    ctx.clock.advance(31)

    assert error_code(_add_willpower(lea, roll_id)) == "not_found"


def test_roll_with_willpower_already_cannot_take_more(ctx: TestContext) -> None:
    lea = player(ctx, "lea.vale")
    isaac = create(lea)
    roll_id = _roll(lea, isaac, attribute="wits", second="investigation", willpower=True).json()[
        "id"
    ]

    assert _add_willpower(lea, roll_id).status_code == 404


# --- Avantage surnaturel --------------------------------------------------------------


def test_supernatural_box_adds_the_advantage_to_an_ordinary_roll(ctx: TestContext) -> None:
    lea = player(ctx, "lea.vale")
    isaac = create(lea)

    roll = _roll(lea, isaac, attribute="wits", second="investigation", supernatural=True).json()

    assert ("supernatural", 1) in _parts(roll)


# --- PNJ simplifié ----------------------------------------------------------------------


def test_simplified_npc_rolls_several_traits_together(ctx: TestContext) -> None:
    gm = game_master(ctx)
    npc = new_npc(gm)

    response = _roll(gm, npc, kind="trait", traits=["power", "finesse"])

    assert response.status_code == 201, response.text
    assert [key for key, _ in _parts(response.json())] == ["power", "finesse"]


def test_simplified_npc_cannot_repeat_a_trait(ctx: TestContext) -> None:
    gm = game_master(ctx)
    npc = new_npc(gm)

    refused = _roll(gm, npc, kind="trait", traits=["power", "power"])

    assert error_code(refused) == "rule_violation"


def test_simplified_npc_rolls_initiative(ctx: TestContext) -> None:
    gm = game_master(ctx)
    npc = new_npc(gm)

    assert _roll(gm, npc, kind="initiative").status_code == 201


# --- Encart d'initiative ----------------------------------------------------------------


def test_initiative_board_opens_for_all_at_the_first_roll(ctx: TestContext) -> None:
    gm, lea, tom = game_master(ctx), player(ctx, "lea.vale"), player(ctx, "tom.marsh")
    empty: dict[str, object] = {"entries": [], "active_id": None}
    assert tom.request("GET", "/api/initiative").json() == empty
    isaac = create(lea)
    ctx.dice.faces = [2]

    _roll(lea, isaac, kind="initiative")

    for viewer in (gm, lea, tom):
        board = viewer.request("GET", "/api/initiative").json()
        assert [entry["character_id"] for entry in board["entries"]] == [isaac["id"]]
        assert board["active_id"] == isaac["id"]

    assert lea.request("DELETE", "/api/initiative").status_code == 403
    assert gm.request("DELETE", "/api/initiative").status_code == 204
    assert tom.request("GET", "/api/initiative").json() == empty


def test_best_score_starts_until_the_gm_passes_the_turn(ctx: TestContext) -> None:
    gm, lea, tom = game_master(ctx), player(ctx, "lea.vale"), player(ctx, "tom.marsh")
    isaac, ruth, npc = create(lea), create(tom), new_npc(gm)

    def active() -> str:
        return str(lea.request("GET", "/api/initiative").json()["active_id"])

    ctx.dice.faces = [2, 8, 10]
    _roll(lea, isaac, kind="initiative")
    assert active() == isaac["id"]
    _roll(tom, ruth, kind="initiative")
    assert active() == ruth["id"]

    gm.request("POST", "/api/initiative/next")
    assert active() == isaac["id"]
    _roll(gm, npc, kind="initiative")
    assert active() == isaac["id"]


def test_new_initiative_roll_replaces_the_previous_one(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    isaac = create(lea)
    ctx.dice.faces = [1, 10]
    _roll(lea, isaac, kind="initiative")
    _roll(lea, isaac, kind="initiative")

    entries = gm.request("GET", "/api/initiative").json()["entries"]

    assert len(entries) == 1


def test_gm_passes_the_turn_down_the_order_then_back_to_the_top(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    isaac = create(lea)
    npc = new_npc(gm)
    ctx.dice.faces = [2, 9]
    _roll(lea, isaac, kind="initiative")
    _roll(gm, npc, kind="initiative")

    def active() -> str | None:
        active_id: str | None = lea.request("GET", "/api/initiative").json()["active_id"]
        return active_id

    entries = gm.request("GET", "/api/initiative").json()["entries"]
    order = [entry["character_id"] for entry in entries]
    assert active() == order[0]

    assert lea.request("POST", "/api/initiative/next").status_code == 403
    assert gm.request("POST", "/api/initiative/next").status_code == 204
    assert active() == order[1]
    gm.request("POST", "/api/initiative/next")
    assert active() == order[0]


def test_gm_hands_the_turn_to_a_listed_character_only(ctx: TestContext) -> None:
    gm, lea = game_master(ctx), player(ctx, "lea.vale")
    isaac = create(lea)
    npc = new_npc(gm)
    ctx.dice.faces = [2, 9]
    _roll(lea, isaac, kind="initiative")
    _roll(gm, npc, kind="initiative")

    pick = {"character_id": isaac["id"]}
    assert lea.request("PUT", "/api/initiative/active", json=pick).status_code == 403
    assert gm.request("PUT", "/api/initiative/active", json=pick).status_code == 204
    assert lea.request("GET", "/api/initiative").json()["active_id"] == isaac["id"]

    stranger = {"character_id": "00000000-0000-0000-0000-000000000000"}
    missing = gm.request("PUT", "/api/initiative/active", json=stranger)
    assert missing.status_code == 404
    assert error_code(missing) == "not_found"

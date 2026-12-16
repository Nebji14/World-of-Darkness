"""Présence des joueurs pendant une partie."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.domain.games import BRIEF_ABSENCE, Attendance, attendance_changes

NOW = datetime(2026, 12, 16, 21, 0, tzinfo=UTC)
LEA = uuid4()


def _passage(account_id: UUID | None, left_ago: timedelta | None = None) -> Attendance:
    left_at = None if left_ago is None else NOW - left_ago
    return Attendance(uuid4(), account_id, NOW - timedelta(hours=1), left_at)


def test_a_connected_player_arrives_once() -> None:
    assert attendance_changes([], {LEA}, NOW).arrived == {LEA}
    assert not attendance_changes([_passage(LEA)], {LEA}, NOW)


def test_a_disconnected_player_leaves() -> None:
    passage = _passage(LEA)

    changes = attendance_changes([passage], set(), NOW)

    assert changes.left == {passage.id}
    assert not changes.arrived


def test_a_brief_absence_resumes_the_passage() -> None:
    passage = _passage(LEA, BRIEF_ABSENCE)

    changes = attendance_changes([passage], {LEA}, NOW)

    assert changes.resumed == {passage.id}
    assert not changes.arrived


def test_a_long_absence_starts_a_new_passage() -> None:
    passage = _passage(LEA, BRIEF_ABSENCE + timedelta(seconds=1))

    changes = attendance_changes([passage], {LEA}, NOW)

    assert changes.arrived == {LEA}
    assert not changes.resumed


def test_the_passage_of_a_deleted_account_ends() -> None:
    passage = _passage(None)

    assert attendance_changes([passage], {LEA}, NOW).left == {passage.id}

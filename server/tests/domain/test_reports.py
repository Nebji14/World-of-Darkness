"""Document remis à l'IA : ordre des paroles, répliques et horaires."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.domain.games import Game
from app.domain.reports import (
    Participant,
    Utterance,
    duration,
    hour,
    long_date,
    split_transcript,
    transcript,
)

# 20 h à Paris, en heure d'hiver.
START = datetime(2026, 12, 16, 19, 0, tzinfo=UTC)


def _line(seconds: float, text: str, speaker: str | None = "Ben", gm: bool = False) -> Utterance:
    return Utterance(START + timedelta(seconds=seconds), speaker, "Isaac", gm, text)


def test_transcript_groups_turns_in_the_order_they_were_spoken() -> None:
    game = Game(uuid4(), START, START + timedelta(hours=3, minutes=12))
    present = [Participant("Ben", "Isaac", ((START, START + timedelta(hours=1)),))]
    lines = [
        _line(12, "J'ouvre la porte."),
        _line(5, "Vous voilà devant la crypte.", "Axel", gm=True),
        _line(20, "Et j'entre."),
        _line(3700, "Adieu.", None),
    ]

    assert transcript(game, present, lines) == (
        "# Partie du 16 décembre 2026\n\n"
        "Durée : 3 h 12\n\n"
        "## Joueurs présents\n\n"
        "- Ben (joue Isaac) : 20 h 00 – 21 h 00\n\n"
        "## Paroles\n\n"
        "[0:00:05] **Maître du jeu** : Vous voilà devant la crypte.\n\n"
        "[0:00:12] **Ben (joue Isaac)** : J'ouvre la porte. Et j'entre.\n\n"
        "[1:01:40] **Ancien joueur** : Adieu.\n"
    )


def test_a_long_silence_starts_a_new_turn() -> None:
    text = transcript(Game(uuid4(), START, START), [], [_line(0, "Un."), _line(60, "Deux.")])

    assert "[0:00:00] **Ben (joue Isaac)** : Un.\n\n[0:01:00]" in text
    assert "- Aucun" in text


def test_dates_follow_paris_time() -> None:
    assert hour(datetime(2026, 7, 1, 18, 5, tzinfo=UTC)) == "20 h 05"
    assert long_date(datetime(2026, 6, 30, 23, 0, tzinfo=UTC)) == "1er juillet 2026"


def test_durations() -> None:
    assert duration(timedelta(seconds=33)) == "moins d'une minute"
    assert duration(timedelta(minutes=45, seconds=50)) == "45 min"
    assert duration(timedelta(hours=3, minutes=5)) == "3 h 05"


def test_a_short_transcript_stays_whole() -> None:
    assert split_transcript("# Partie\n\nUn.") == ["# Partie\n\nUn."]


def test_a_long_transcript_is_split_between_turns() -> None:
    turns = [f"{number} " + "a" * 1_000 for number in range(600)]

    parts = split_transcript("\n\n".join(turns))

    assert len(parts) == 8
    assert "\n\n".join(parts).split("\n\n") == turns
    assert max(map(len, parts)) < 1.1 * min(map(len, parts))

"""Datation et tri des phrases transcrites."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.domain.games import Game
from app.domain.speech import ClipPiece, Segment, Word, is_wave, sentences, spoken_lines

NOW = datetime(2026, 12, 16, 21, 0, tzinfo=UTC)
GAME = Game(uuid4(), NOW - timedelta(hours=1))


def _s(value: float) -> timedelta:
    return timedelta(seconds=value)


def test_each_sentence_gets_the_time_it_was_spoken() -> None:
    # Deux prises de parole : il y a 30 s, puis il y a 8 s.
    pieces = [ClipPiece(_s(0), _s(30)), ClipPiece(_s(5), _s(8))]
    segments = [Segment(_s(0), " Je  fouille. "), Segment(_s(3), "Et toi ?"), Segment(_s(6), "Non")]

    lines = spoken_lines(segments, pieces, NOW, GAME)

    assert [(NOW - line.spoken_at, line.text) for line in lines] == [
        (_s(30), "Je fouille."),
        (_s(27), "Et toi ?"),
        (_s(7), "Non"),
    ]


@pytest.mark.parametrize(
    "segment",
    [
        Segment(_s(0), "   "),
        Segment(_s(0), "euh", silence=0.9, confidence=-1.4),
        Segment(_s(0), "Sous-titres réalisés par la communauté d'Amara.org"),
    ],
)
def test_noise_is_dropped(segment: Segment) -> None:
    assert spoken_lines([segment], [ClipPiece(_s(0), _s(5))], NOW, GAME) == []


@pytest.mark.parametrize(
    "stopped",
    [
        replace(GAME, ended_at=NOW - _s(20)),
        replace(GAME, recording_paused_at=NOW - _s(20)),
    ],
)
def test_words_after_the_end_or_the_pause_are_dropped(stopped: Game) -> None:
    pieces = [ClipPiece(_s(0), _s(30)), ClipPiece(_s(5), _s(8))]

    lines = spoken_lines([Segment(_s(0), "avant"), Segment(_s(5), "après")], pieces, NOW, stopped)

    assert [line.text for line in lines] == ["avant"]


def test_words_before_the_game_are_dropped() -> None:
    assert spoken_lines([Segment(_s(0), "avant")], [ClipPiece(_s(0), _s(4000))], NOW, GAME) == []


def test_wave_signature() -> None:
    assert is_wave(b"RIFF\x00\x00\x00\x00WAVEfmt ")
    assert not is_wave(b"OggS")


def test_words_are_cut_at_the_end_of_a_sentence_or_when_it_is_too_long() -> None:
    words = [Word(_s(0), "Qui"), Word(_s(1), "va ?"), Word(_s(2), "Moi"), Word(_s(20), "aussi")]

    assert sentences(words) == [
        Segment(_s(0), "Qui va ?"),
        Segment(_s(2), "Moi"),
        Segment(_s(20), "aussi"),
    ]
    assert sentences([]) == []

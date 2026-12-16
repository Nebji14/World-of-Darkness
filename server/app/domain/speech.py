"""Règles de la transcription : datation et tri des phrases reconnues.

Un extrait sonore réunit plusieurs prises de parole, silences retirés. Chaque
morceau garde son heure réelle, pour que les paroles de tous se rangent dans
l'ordre où elles ont été dites.

Module pur : aucun accès réseau ni base de données.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.games import Game

# Extrait le plus long accepté : 140 secondes en 16 kHz, 16 bits, mono.
MAX_CLIP_BYTES = 4_500_000
MAX_PIECES = 130
MAX_LINE_LENGTH = 2000
# Les derniers extraits arrivent après l'arrêt de la partie.
LATE_CLIP_DELAY = timedelta(hours=1)

_SENTENCE_ENDS = (".", "?", "!", "…")
# Sans ponctuation, une phrase est tout de même coupée pour rester bien datée.
_LONGEST_SENTENCE = timedelta(seconds=15)

_SILENCE_PROBABILITY = 0.6
_WEAK_CONFIDENCE = -1.0
# Phrases que le modèle invente sur un bruit de fond, apprises de sous-titres.
_INVENTED = (
    "sous-titres réalisés par",
    "sous-titrage",
    "amara.org",
    "merci d'avoir regardé",
)


@dataclass(frozen=True, slots=True)
class ClipPiece:
    """Prise de parole dans un extrait.

    Attributs:
        offset: position dans l'extrait.
        age: temps écoulé entre le début de la parole et l'envoi. L'heure du
            poste n'est pas transmise : elle peut être fausse.
    """

    offset: timedelta
    age: timedelta


@dataclass(frozen=True, slots=True)
class Segment:
    """Phrase reconnue dans un extrait.

    Attributs:
        silence: probabilité que le passage ne contienne aucune parole.
        confidence: confiance moyenne du modèle (logarithme, 0 au mieux).
    """

    start: timedelta
    text: str
    silence: float = 0.0
    confidence: float = 0.0


@dataclass(frozen=True, slots=True)
class Word:
    """Mot reconnu, avec sa position dans l'extrait."""

    start: timedelta
    text: str


@dataclass(frozen=True, slots=True)
class SpokenLine:
    """Phrase dite pendant la partie."""

    spoken_at: datetime
    text: str


def is_wave(content: bytes) -> bool:
    """Reconnaît un fichier son WAVE à sa signature."""
    return content[:4] == b"RIFF" and content[8:12] == b"WAVE"


def sentences(words: list[Word]) -> list[Segment]:
    """Réunit des mots datés en phrases, chacune à l'heure de son premier mot."""
    result: list[Segment] = []
    current: list[Word] = []
    for word in words:
        if current and (
            current[-1].text.endswith(_SENTENCE_ENDS)
            or word.start - current[0].start > _LONGEST_SENTENCE
        ):
            result.append(_sentence(current))
            current = []
        current.append(word)
    if current:
        result.append(_sentence(current))
    return result


def _sentence(words: list[Word]) -> Segment:
    return Segment(words[0].start, " ".join(word.text for word in words))


def spoken_lines(
    segments: list[Segment], pieces: list[ClipPiece], received_at: datetime, game: Game
) -> list[SpokenLine]:
    """Date les phrases reconnues et écarte celles qui ne sont pas à garder.

    Args:
        pieces: prises de parole de l'extrait, dans l'ordre ; au moins une.
        received_at: heure de réception de l'extrait.
    """
    lines = []
    for segment in segments:
        text = " ".join(segment.text.split())[:MAX_LINE_LENGTH]
        if not text or not _is_speech(segment, text):
            continue
        piece = next((p for p in reversed(pieces) if p.offset <= segment.start), pieces[0])
        spoken_at = received_at - piece.age + max(segment.start - piece.offset, timedelta())
        if _is_recorded(game, spoken_at):
            lines.append(SpokenLine(spoken_at, text))
    return lines


def _is_speech(segment: Segment, text: str) -> bool:
    if segment.silence > _SILENCE_PROBABILITY and segment.confidence < _WEAK_CONFIDENCE:
        return False
    lowered = text.lower()
    return not any(phrase in lowered for phrase in _INVENTED)


def _is_recorded(game: Game, moment: datetime) -> bool:
    """Indique si l'enregistrement tournait, à quelques secondes de réseau près."""
    margin = timedelta(seconds=3)
    limits = [limit for limit in (game.ended_at, game.recording_paused_at) if limit is not None]
    return game.started_at - margin <= moment and all(moment <= limit + margin for limit in limits)

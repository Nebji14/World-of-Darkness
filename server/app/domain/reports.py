"""Compte rendu d'une partie : document de départ et résumé.

Les paroles de tous sont réunies dans un document Markdown, que l'IA lit pour
rédiger le résumé.

Module pur : aucun accès réseau ni base de données.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.games import Game

MAX_TITLE_LENGTH = 120
MAX_BODY_LENGTH = 40_000
MAX_FOLDER_NAME_LENGTH = 60
GM_LABEL = "Maître du jeu"
FORMER_PLAYER_LABEL = "Ancien joueur"

_PARIS = ZoneInfo("Europe/Paris")
# Une personne qui reprend aussitôt la parole poursuit la même réplique.
_SAME_TURN = timedelta(seconds=20)
# Longueur d'un extrait, en signes : un quart d'heure environ d'une table bavarde.
_PART_LENGTH = 40_000
_MAX_PARTS = 8
_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


class ReportStatus(StrEnum):
    """Avancement d'un résumé."""

    WRITING = "writing"
    READY = "ready"
    EMPTY = "empty"
    FAILED = "failed"


class ReportFailure(StrEnum):
    """Raison d'un résumé non rédigé."""

    NOT_CONFIGURED = "not_configured"
    BUSY = "busy"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class Report:
    """Résumé d'une partie.

    Attributs:
        failure: raison du dernier échec, ``None`` sinon. Le texte précédent
            est alors conservé.
        revision: augmente à chaque changement du texte.
    """

    status: ReportStatus
    failure: ReportFailure | None = None
    title: str = ""
    body: str = ""
    revision: int = 0


@dataclass(frozen=True, slots=True)
class Participant:
    """Joueur présent pendant une partie, avec ses passages dans l'ordre.

    Attributs:
        name: ``None`` si le compte a été supprimé.
        visits: arrivées et départs.
    """

    name: str | None
    character: str | None
    visits: tuple[tuple[datetime, datetime], ...]


@dataclass(frozen=True, slots=True)
class Utterance:
    """Phrase dite pendant une partie, et son auteur.

    Attributs:
        speaker: nom affiché, ``None`` si le compte a été supprimé.
    """

    spoken_at: datetime
    speaker: str | None
    character: str | None
    is_gm: bool
    text: str


@dataclass(frozen=True, slots=True)
class PlayedGame:
    """Partie terminée, pour l'historique. ``report`` vaut ``None`` s'il n'a jamais été demandé."""

    id: UUID
    started_at: datetime
    ended_at: datetime
    players: int
    report: Report | None
    folder_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class GameFolder:
    """Dossier où le MJ range des parties terminées."""

    id: UUID
    name: str


@dataclass(frozen=True, slots=True)
class WrittenReport:
    """Titre et texte rédigés par l'IA."""

    title: str
    body: str


def transcript(game: Game, participants: list[Participant], lines: list[Utterance]) -> str:
    """Réunit les paroles d'une partie dans un document Markdown.

    Les phrases consécutives d'une même personne forment une seule réplique,
    précédée du temps écoulé depuis le début.
    """
    ended_at = game.ended_at or game.started_at
    parts = [
        f"# Partie du {long_date(game.started_at)}",
        f"Durée : {duration(ended_at - game.started_at)}",
        "## Joueurs présents",
        "\n".join(f"- {_named(p.name, p.character)} : {visits(p)}" for p in participants)
        or "- Aucun",
        "## Paroles",
    ]
    turn: list[str] = []
    previous: Utterance | None = None
    for line in sorted(lines, key=lambda item: item.spoken_at):
        if (
            previous is not None
            and _speaker(previous) == _speaker(line)
            and line.spoken_at - previous.spoken_at <= _SAME_TURN
        ):
            turn.append(line.text)
        else:
            if turn:
                parts.append(" ".join(turn))
            elapsed = max(line.spoken_at - game.started_at, timedelta())
            turn = [f"[{_clock(elapsed)}] **{_speaker(line)}** : {line.text}"]
        previous = line
    if turn:
        parts.append(" ".join(turn))
    return "\n\n".join(parts) + "\n"


def split_transcript(document: str) -> list[str]:
    """Découpe une transcription en extraits de taille proche, sans couper une réplique."""
    count = min(_MAX_PARTS, -(-len(document) // _PART_LENGTH)) or 1
    size = len(document) / count
    parts: list[list[str]] = [[] for _ in range(count)]
    position = 0
    for line in document.split("\n\n"):
        parts[min(count - 1, int(position / size)) if size else 0].append(line)
        position += len(line) + 2
    return ["\n\n".join(lines) for lines in parts if lines]


def long_date(moment: datetime) -> str:
    """Date en toutes lettres, à l'heure de Paris : « 16 décembre 2026 »."""
    local = moment.astimezone(_PARIS)
    day = "1er" if local.day == 1 else str(local.day)
    return f"{day} {_MONTHS[local.month - 1]} {local.year}"


def hour(moment: datetime) -> str:
    """Heure de Paris : « 20 h 05 »."""
    local = moment.astimezone(_PARIS)
    return f"{local.hour} h {local.minute:02}"


def duration(length: timedelta) -> str:
    """Durée arrondie à la minute : « 3 h 12 », « 45 min », « moins d'une minute »."""
    hours, minutes = divmod(int(length.total_seconds()) // 60, 60)
    if hours:
        return f"{hours} h {minutes:02}"
    return f"{minutes} min" if minutes else "moins d'une minute"


def visits(participant: Participant) -> str:
    """Horaires de présence d'un joueur : « 20 h 05 – 21 h 10, 21 h 30 – 23 h 00 »."""
    return ", ".join(f"{hour(start)} – {hour(end)}" for start, end in participant.visits)


def _speaker(line: Utterance) -> str:
    return GM_LABEL if line.is_gm else _named(line.speaker, line.character)


def _named(name: str | None, character: str | None) -> str:
    if name is None:
        return FORMER_PLAYER_LABEL
    return f"{name} (joue {character})" if character else name


def _clock(elapsed: timedelta) -> str:
    minutes, seconds = divmod(int(elapsed.total_seconds()), 60)
    return f"{minutes // 60}:{minutes % 60:02}:{seconds:02}"

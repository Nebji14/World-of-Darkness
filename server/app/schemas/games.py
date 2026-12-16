"""Modèles d'entrée et de sortie des parties."""

from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.domain.games import Game
from app.domain.speech import ClipPiece

# Prise de parole d'un extrait, en millisecondes : « position:ancienneté ».
PieceParam = Annotated[str, StringConstraints(pattern=r"^[0-9]{1,6}:[0-9]{1,8}$")]


class RunningGameResponse(BaseModel):
    """Partie en cours et état de son enregistrement."""

    id: UUID
    started_at: datetime
    recording_paused: bool


class CurrentGameResponse(BaseModel):
    """Partie en cours ; ``game`` vaut ``None`` entre deux parties."""

    game: RunningGameResponse | None

    @classmethod
    def from_game(cls, game: Game | None) -> "CurrentGameResponse":
        """Projette la partie en cours vers sa représentation publique."""
        if game is None:
            return cls(game=None)
        return cls(
            game=RunningGameResponse(
                id=game.id,
                started_at=game.started_at,
                recording_paused=game.recording_paused_at is not None,
            )
        )


class RecordingRequest(BaseModel):
    """Suspend ou relance l'enregistrement."""

    paused: bool


def to_piece(value: str) -> ClipPiece:
    """Convertit une prise de parole validée par ``PieceParam``."""
    offset, age = value.split(":")
    return ClipPiece(timedelta(milliseconds=int(offset)), timedelta(milliseconds=int(age)))

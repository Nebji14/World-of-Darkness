"""Modèles de sortie des parties."""

from datetime import datetime

from pydantic import BaseModel

from app.domain.games import Game


class CurrentGameResponse(BaseModel):
    """Partie en cours ; ``started_at`` vaut ``None`` entre deux parties."""

    started_at: datetime | None

    @classmethod
    def from_game(cls, game: Game | None) -> "CurrentGameResponse":
        """Projette la partie en cours vers sa représentation publique."""
        return cls(started_at=None if game is None else game.started_at)

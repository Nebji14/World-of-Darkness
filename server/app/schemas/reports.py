"""Modèles d'entrée et de sortie de l'historique des parties."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.domain.reports import (
    MAX_BODY_LENGTH,
    MAX_FOLDER_NAME_LENGTH,
    MAX_TITLE_LENGTH,
    Participant,
    PlayedGame,
    ReportFailure,
    ReportStatus,
    WrittenReport,
)
from app.services.reports import GameDetails


class PlayedGameResponse(BaseModel):
    """Partie terminée dans la liste ; ``status`` vaut ``None`` sans résumé demandé."""

    id: UUID
    started_at: datetime
    ended_at: datetime
    players: int
    folder_id: UUID | None
    status: ReportStatus | None
    failure: ReportFailure | None
    title: str

    @classmethod
    def from_game(cls, game: PlayedGame) -> "PlayedGameResponse":
        """Projette une partie vers sa représentation publique."""
        return cls(**_summary(game))


class VisitResponse(BaseModel):
    """Passage d'un joueur."""

    arrived_at: datetime
    left_at: datetime


class ParticipantResponse(BaseModel):
    """Joueur présent ; ``name`` vaut ``None`` si son compte a été supprimé."""

    name: str | None
    character: str | None
    visits: list[VisitResponse]

    @classmethod
    def from_participant(cls, participant: Participant) -> "ParticipantResponse":
        """Projette la présence d'un joueur."""
        return cls(
            name=participant.name,
            character=participant.character,
            visits=[VisitResponse(arrived_at=a, left_at=b) for a, b in participant.visits],
        )


class GameDetailsResponse(PlayedGameResponse):
    """Partie terminée avec son résumé et ses joueurs."""

    body: str
    revision: int
    participants: list[ParticipantResponse]

    @classmethod
    def from_details(cls, details: GameDetails) -> "GameDetailsResponse":
        """Projette le détail d'une partie."""
        report = details.game.report
        return cls(
            **_summary(details.game),
            body=report.body if report else "",
            revision=report.revision if report else 0,
            participants=[ParticipantResponse.from_participant(p) for p in details.participants],
        )


class EditReportRequest(BaseModel):
    """Correction du résumé par le MJ."""

    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TITLE_LENGTH)
    ]
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_BODY_LENGTH)
    ]
    revision: int = Field(ge=0, le=2_147_483_647)

    def text(self) -> WrittenReport:
        """Retourne le titre et le texte saisis."""
        return WrittenReport(self.title, self.body)


class GameFolderResponse(BaseModel):
    """Dossier de l'historique."""

    id: UUID
    name: str


class GameFolderRequest(BaseModel):
    """Nom d'un dossier à créer ou à renommer."""

    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_FOLDER_NAME_LENGTH),
    ]


class FileGameRequest(BaseModel):
    """Dossier où ranger une partie ; ``None`` l'en sort."""

    folder_id: UUID | None


def _summary(game: PlayedGame) -> dict[str, object]:
    report = game.report
    return {
        "id": game.id,
        "started_at": game.started_at,
        "ended_at": game.ended_at,
        "players": game.players,
        "folder_id": game.folder_id,
        "status": report.status if report else None,
        "failure": report.failure if report else None,
        "title": report.title if report else "",
    }

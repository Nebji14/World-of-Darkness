"""Routes de l'historique des parties, réservées au MJ."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import ContainerDep, CurrentGm, enforce_rate_limit
from app.schemas.reports import EditReportRequest, GameDetailsResponse, PlayedGameResponse

# Chaque demande consomme l'offre du service de résumé.
_REWRITE_LIMIT = 10
_REWRITE_WINDOW_SECONDS = 3600.0

router = APIRouter(prefix="/api/game-reports", tags=["game-reports"])


@router.get("")
async def list_games(container: ContainerDep, _gm: CurrentGm) -> list[PlayedGameResponse]:
    """Retourne les parties terminées, la plus récente d'abord."""
    games = await container.report_service.list_games()
    return [PlayedGameResponse.from_game(game) for game in games]


@router.get("/{game_id}")
async def details(game_id: UUID, container: ContainerDep, _gm: CurrentGm) -> GameDetailsResponse:
    """Retourne une partie, ses joueurs et son résumé."""
    return GameDetailsResponse.from_details(await container.report_service.details(game_id))


@router.put("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def edit(
    game_id: UUID, payload: EditReportRequest, container: ContainerDep, _gm: CurrentGm
) -> None:
    """Enregistre la correction du résumé."""
    await container.report_service.edit(game_id, payload.text(), payload.revision)


@router.delete("/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(game_id: UUID, container: ContainerDep, _gm: CurrentGm) -> None:
    """Supprime définitivement une partie, ses paroles et son résumé."""
    await container.report_service.delete(game_id)


@router.post("/{game_id}/summary", status_code=status.HTTP_204_NO_CONTENT)
async def rewrite(game_id: UUID, container: ContainerDep, gm: CurrentGm) -> None:
    """Demande un nouveau résumé, rédigé en arrière-plan."""
    enforce_rate_limit(
        container.rate_limiter, f"reports:write:{gm.id}", _REWRITE_LIMIT, _REWRITE_WINDOW_SECONDS
    )
    await container.report_service.rewrite(game_id)


@router.get("/{game_id}/pdf")
async def pdf(game_id: UUID, container: ContainerDep, _gm: CurrentGm) -> Response:
    """Retourne le résumé mis en page."""
    return Response(
        await container.report_service.pdf(game_id),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="resume.pdf"',
            "Cache-Control": "no-store",
        },
    )

"""Routes des parties. Le démarrage, l'arrêt et la pause sont réservés au MJ."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, status

from app.api.deps import ContainerDep, CurrentAccount, enforce_rate_limit
from app.api.uploads import read_body
from app.domain.speech import MAX_CLIP_BYTES, MAX_PIECES
from app.schemas.games import CurrentGameResponse, PieceParam, RecordingRequest, to_piece

# Un navigateur envoie deux ou trois extraits par minute ; la marge couvre un
# rattrapage après une coupure.
_CLIP_LIMIT = 20
_CLIP_WINDOW_SECONDS = 60.0

router = APIRouter(prefix="/api/games", tags=["games"])


@router.get("/current")
async def current(container: ContainerDep, _account: CurrentAccount) -> CurrentGameResponse:
    """Retourne la partie en cours, la même pour toute la table."""
    return CurrentGameResponse.from_game(await container.game_service.current())


@router.post("/current", status_code=status.HTTP_204_NO_CONTENT)
async def start(container: ContainerDep, account: CurrentAccount) -> None:
    """Démarre une partie."""
    await container.game_service.start(account)


@router.delete("/current", status_code=status.HTTP_204_NO_CONTENT)
async def end(container: ContainerDep, account: CurrentAccount) -> None:
    """Arrête la partie en cours ; elle reste enregistrée."""
    await container.game_service.end(account)


@router.put("/current/recording", status_code=status.HTTP_204_NO_CONTENT)
async def pause_recording(
    payload: RecordingRequest, container: ContainerDep, account: CurrentAccount
) -> None:
    """Suspend ou relance l'enregistrement de la partie en cours."""
    await container.game_service.pause_recording(account, payload.paused)


@router.post("/{game_id}/clips/{clip_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_clip(
    game_id: UUID,
    clip_id: UUID,
    request: Request,
    container: ContainerDep,
    account: CurrentAccount,
    piece: Annotated[list[PieceParam], Query(min_length=1, max_length=MAX_PIECES)],
) -> None:
    """Transcrit un extrait de la voix du participant, envoyé tel quel dans le corps."""
    enforce_rate_limit(
        container.rate_limiter, f"games:clip:{account.id}", _CLIP_LIMIT, _CLIP_WINDOW_SECONDS
    )
    audio = await read_body(request, MAX_CLIP_BYTES)
    await container.recording_service.add_clip(
        account, game_id, clip_id, [to_piece(value) for value in piece], audio
    )

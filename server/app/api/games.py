"""Routes des parties. Le démarrage et l'arrêt sont réservés au MJ."""

from fastapi import APIRouter, status

from app.api.deps import ContainerDep, CurrentAccount
from app.schemas.games import CurrentGameResponse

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

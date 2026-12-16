"""Routes de l'encart d'initiative. Le tour et la fermeture sont réservés au MJ."""

from fastapi import APIRouter, status

from app.api.deps import ContainerDep, CurrentAccount
from app.schemas.initiative import InitiativeResponse, InitiativeSelectRequest

router = APIRouter(prefix="/api/initiative", tags=["initiative"])


@router.get("")
async def current(container: ContainerDep, _account: CurrentAccount) -> InitiativeResponse:
    """Retourne l'encart, le même pour toute la table."""
    return InitiativeResponse.from_view(container.initiative_service.view())


@router.post("/next", status_code=status.HTTP_204_NO_CONTENT)
async def next_turn(container: ContainerDep, account: CurrentAccount) -> None:
    """Passe la main au personnage suivant."""
    await container.initiative_service.advance(account)


@router.put("/active", status_code=status.HTTP_204_NO_CONTENT)
async def select_turn(
    payload: InitiativeSelectRequest, container: ContainerDep, account: CurrentAccount
) -> None:
    """Donne la main à un personnage de la liste."""
    await container.initiative_service.select(account, payload.character_id)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def close(container: ContainerDep, account: CurrentAccount) -> None:
    """Ferme l'encart et efface les jets."""
    await container.initiative_service.close(account)

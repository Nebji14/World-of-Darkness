"""Routes des dossiers de l'historique des parties, réservées au MJ."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import ContainerDep, CurrentGm
from app.schemas.reports import FileGameRequest, GameFolderRequest, GameFolderResponse

router = APIRouter(prefix="/api", tags=["game-folders"])


@router.get("/game-folders")
async def list_folders(container: ContainerDep, _gm: CurrentGm) -> list[GameFolderResponse]:
    """Retourne les dossiers."""
    folders = await container.game_folder_service.list_folders()
    return [GameFolderResponse(id=folder.id, name=folder.name) for folder in folders]


@router.post("/game-folders", status_code=status.HTTP_201_CREATED)
async def create(
    payload: GameFolderRequest, container: ContainerDep, _gm: CurrentGm
) -> GameFolderResponse:
    """Crée un dossier."""
    folder_id = await container.game_folder_service.create(payload.name)
    return GameFolderResponse(id=folder_id, name=payload.name)


@router.patch("/game-folders/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def rename(
    folder_id: UUID, payload: GameFolderRequest, container: ContainerDep, _gm: CurrentGm
) -> None:
    """Renomme un dossier."""
    await container.game_folder_service.rename(folder_id, payload.name)


@router.delete("/game-folders/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(folder_id: UUID, container: ContainerDep, _gm: CurrentGm) -> None:
    """Supprime un dossier ; ses parties restent dans l'historique."""
    await container.game_folder_service.delete(folder_id)


@router.put("/game-reports/{game_id}/folder", status_code=status.HTTP_204_NO_CONTENT)
async def file_game(
    game_id: UUID, payload: FileGameRequest, container: ContainerDep, _gm: CurrentGm
) -> None:
    """Range une partie dans un dossier, ou l'en sort."""
    await container.game_folder_service.file_game(game_id, payload.folder_id)

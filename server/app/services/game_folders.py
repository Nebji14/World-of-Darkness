"""Rangement de l'historique des parties en dossiers, par le MJ."""

from collections.abc import Awaitable, Callable
from typing import Protocol
from uuid import UUID

from app.core.errors import AppError, ErrorCode
from app.domain.reports import GameFolder


class GameFolderStore(Protocol):
    """Accès aux dossiers attendu par le service."""

    async def list_folders(self) -> list[GameFolder]: ...

    async def create(self, name: str) -> UUID: ...

    async def rename(self, folder_id: UUID, name: str) -> bool: ...

    async def delete(self, folder_id: UUID) -> bool: ...

    async def file_game(self, game_id: UUID, folder_id: UUID | None) -> bool: ...


class GameFolderService:
    """Gère les dossiers de parties. Les droits sont contrôlés par les routes.

    Args:
        folders: accès aux dossiers.
        notify: signale le changement aux fenêtres du MJ.
    """

    def __init__(self, folders: GameFolderStore, notify: Callable[[], Awaitable[None]]) -> None:
        self._folders = folders
        self._notify = notify

    async def list_folders(self) -> list[GameFolder]:
        """Retourne les dossiers, dans l'ordre de leur création."""
        return await self._folders.list_folders()

    async def create(self, name: str) -> UUID:
        """Crée un dossier et retourne son identifiant."""
        folder_id = await self._folders.create(name)
        await self._notify()
        return folder_id

    async def rename(self, folder_id: UUID, name: str) -> None:
        """Renomme un dossier.

        Raises:
            AppError: ``not_found`` s'il n'existe pas.
        """
        await self._require(self._folders.rename(folder_id, name))

    async def delete(self, folder_id: UUID) -> None:
        """Supprime un dossier, jamais les parties qu'il contient.

        Raises:
            AppError: ``not_found`` s'il n'existe pas.
        """
        await self._require(self._folders.delete(folder_id))

    async def file_game(self, game_id: UUID, folder_id: UUID | None) -> None:
        """Range une partie terminée, ou la sort de son dossier avec ``None``.

        Raises:
            AppError: ``not_found`` si la partie ou le dossier n'existe pas.
        """
        await self._require(self._folders.file_game(game_id, folder_id))

    async def _require(self, change: Awaitable[bool]) -> None:
        if not await change:
            raise AppError(ErrorCode.NOT_FOUND, "Partie ou dossier introuvable.", status_code=404)
        await self._notify()

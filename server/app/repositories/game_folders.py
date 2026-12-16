"""Accès aux données des dossiers de l'historique des parties."""

from uuid import UUID

import asyncpg

from app.domain.reports import GameFolder


class PgGameFolderRepository:
    """Dépôt des dossiers sur PostgreSQL.

    Args:
        pool: pool de connexions asyncpg.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def list_folders(self) -> list[GameFolder]:
        """Retourne les dossiers, dans l'ordre de leur création."""
        rows = await self._pool.fetch("select id, name from game_folder order by created_at, id")
        return [GameFolder(row["id"], row["name"]) for row in rows]

    async def create(self, name: str) -> UUID:
        """Crée un dossier et retourne son identifiant."""
        folder_id: UUID = await self._pool.fetchval(
            "insert into game_folder (name) values ($1) returning id", name
        )
        return folder_id

    async def rename(self, folder_id: UUID, name: str) -> bool:
        """Renomme un dossier ; ``False`` s'il n'existe pas."""
        found = await self._pool.fetchval(
            "update game_folder set name = $2 where id = $1 returning id", folder_id, name
        )
        return found is not None

    async def delete(self, folder_id: UUID) -> bool:
        """Supprime un dossier ; ses parties n'en ont alors plus."""
        found = await self._pool.fetchval(
            "delete from game_folder where id = $1 returning id", folder_id
        )
        return found is not None

    async def file_game(self, game_id: UUID, folder_id: UUID | None) -> bool:
        """Range une partie terminée ; ``False`` si elle ou le dossier n'existe pas."""
        try:
            found = await self._pool.fetchval(
                "update game set folder_id = $2 "
                "where id = $1 and ended_at is not null returning id",
                game_id,
                folder_id,
            )
        except asyncpg.ForeignKeyViolationError:
            return False
        return found is not None

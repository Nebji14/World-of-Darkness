"""Cas d'usage des échanges privés : retrouver ses conversations et les marquer lues."""

from typing import Protocol
from uuid import UUID

from app.domain.accounts import Account
from app.domain.chat import PrivateThread


class PrivateThreadStore(Protocol):
    """Contrat d'accès aux échanges privés attendu par le service."""

    async def list_for(self, viewer_id: UUID) -> list[PrivateThread]: ...

    async def mark_read(self, viewer_id: UUID, peer_id: UUID, position: int) -> None: ...


class PrivateThreadService:
    """Donne à chacun ses seuls échanges : la lecture part toujours de son compte.

    Args:
        threads: dépôt des échanges privés.
    """

    def __init__(self, threads: PrivateThreadStore) -> None:
        self._threads = threads

    async def list_for(self, viewer: Account) -> list[PrivateThread]:
        """Retourne les échanges de ``viewer``, du plus récent au plus ancien."""
        return await self._threads.list_for(viewer.id)

    async def mark_read(self, viewer: Account, peer_id: UUID, position: int) -> None:
        """Éteint le voyant de l'échange avec ``peer_id``, jusqu'au message ``position``."""
        await self._threads.mark_read(viewer.id, peer_id, position)

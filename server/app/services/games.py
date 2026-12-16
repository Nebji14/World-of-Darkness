"""Parties de la campagne : démarrage et arrêt par le MJ, présence des joueurs.

Une partie délimite la séance sans rien fermer : la table et le chat restent
accessibles entre deux parties. Elle vit en base, et continue donc après un
redémarrage du serveur.
"""

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from app.core.errors import AppError, ErrorCode
from app.domain.accounts import Account, Role
from app.domain.games import Attendance, AttendanceChanges, Game, attendance_changes

logger = logging.getLogger(__name__)


class GameStore(Protocol):
    """Accès aux parties attendu par le service."""

    async def current(self) -> Game | None: ...

    async def start(self, now: datetime) -> bool: ...

    async def end(self, game_id: UUID, now: datetime) -> None: ...

    async def set_recording_paused(self, game_id: UUID, paused_at: datetime | None) -> None: ...

    async def latest_attendance(self, game_id: UUID) -> list[Attendance]: ...

    async def apply_attendance(
        self, game_id: UUID, changes: AttendanceChanges, now: datetime
    ) -> None: ...


class Presence(Protocol):
    """Joueurs connectés à la table."""

    def online_accounts(self) -> set[UUID]: ...


class GameBroadcaster(Protocol):
    """Signale le début ou la fin d'une partie ; chacun relit l'état."""

    async def game_changed(self) -> None: ...


class EndedGameListener(Protocol):
    """Prévenu de la fin d'une partie, pour en rédiger le résumé."""

    async def game_ended(self, game_id: UUID) -> None: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


class GameService:
    """Ouvre et termine les parties, et y note qui est présent.

    Args:
        games: accès aux parties enregistrées.
        presence: joueurs connectés à la table.
        broadcaster: diffusion du changement à la table.
        reports: rédaction du résumé à la fin d'une partie.
        now: horloge, remplacée par les tests.
    """

    def __init__(
        self,
        games: GameStore,
        presence: Presence,
        broadcaster: GameBroadcaster,
        reports: EndedGameListener,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._games = games
        self._presence = presence
        self._broadcaster = broadcaster
        self._reports = reports
        self._now = now
        # Deux connexions simultanées ne doivent pas noter deux fois une arrivée.
        self._lock = asyncio.Lock()

    async def current(self) -> Game | None:
        """Retourne la partie en cours, ``None`` entre deux parties."""
        return await self._games.current()

    async def start(self, actor: Account) -> None:
        """Démarre une partie ; sans effet si une partie est déjà en cours.

        Raises:
            AppError: ``forbidden`` pour un joueur.
        """
        _require_gm(actor)
        async with self._lock:
            if not await self._games.start(self._now()):
                return
            await self._record_attendance()
        await self._broadcaster.game_changed()

    async def end(self, actor: Account) -> None:
        """Arrête la partie en cours ; sans effet entre deux parties.

        Raises:
            AppError: ``forbidden`` pour un joueur.
        """
        _require_gm(actor)
        async with self._lock:
            game = await self._games.current()
            if game is None:
                return
            await self._games.end(game.id, self._now())
        await self._broadcaster.game_changed()
        await self._reports.game_ended(game.id)

    async def pause_recording(self, actor: Account, paused: bool) -> None:
        """Suspend ou relance l'enregistrement, sans arrêter la partie.

        Sans effet entre deux parties, ou si l'enregistrement est déjà dans cet état.

        Raises:
            AppError: ``forbidden`` pour un joueur.
        """
        _require_gm(actor)
        async with self._lock:
            game = await self._games.current()
            if game is None or (game.recording_paused_at is not None) is paused:
                return
            await self._games.set_recording_paused(game.id, self._now() if paused else None)
        await self._broadcaster.game_changed()

    async def presence_changed(self) -> None:
        """Met la présence enregistrée à jour après une arrivée ou un départ.

        Une panne de la base est journalisée sans empêcher d'entrer à la table :
        la prochaine arrivée ou le prochain départ rattrape l'écart.
        """
        try:
            async with self._lock:
                await self._record_attendance()
        except Exception:
            logger.exception("Présence à la partie non enregistrée")

    async def _record_attendance(self) -> None:
        game = await self._games.current()
        if game is None:
            return
        now = self._now()
        latest = await self._games.latest_attendance(game.id)
        changes = attendance_changes(latest, self._presence.online_accounts(), now)
        if changes:
            await self._games.apply_attendance(game.id, changes, now)


def _require_gm(actor: Account) -> None:
    if actor.role is not Role.GM:
        raise AppError(ErrorCode.FORBIDDEN, "Réservé au MJ.", status_code=403)

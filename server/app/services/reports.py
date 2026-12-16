"""Résumés des parties : rédaction automatique, correction par le MJ, PDF.

À l'arrêt d'une partie, les paroles sont réunies dans un document que l'IA
résume. La rédaction dure plusieurs minutes : elle se poursuit en arrière-plan,
et reprend si le serveur redémarre entre-temps.
"""

import asyncio
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from app.core.errors import AppError, ErrorCode
from app.domain.accounts import Account
from app.domain.games import Game
from app.domain.reports import (
    Participant,
    PlayedGame,
    ReportFailure,
    ReportStatus,
    Utterance,
    WrittenReport,
    transcript,
)
from app.gateways.gemini import WritingBusyError, WritingError, WritingNotConfiguredError
from app.services.report_pdf import render_pdf

logger = logging.getLogger(__name__)

# Temps laissé aux derniers extraits de voix pour arriver et être transcrits.
_LAST_CLIPS_SECONDS = 20.0
# Attentes entre deux essais : les pics de saturation du service durent souvent peu.
_RETRY_SECONDS = (15.0, 30.0, 60.0, 300.0, 900.0)


class ReportStore(Protocol):
    """Accès aux parties terminées et à leur résumé."""

    async def list_games(self) -> list[PlayedGame]: ...

    async def get_game(self, game_id: UUID) -> PlayedGame | None: ...

    async def participants(self, game_id: UUID) -> list[Participant]: ...

    async def utterances(self, game_id: UUID) -> list[Utterance]: ...

    async def writing(self) -> list[UUID]: ...

    async def begin(self, game_id: UUID) -> None: ...

    async def finish(
        self, game_id: UUID, transcript: str, written: WrittenReport | None, now: datetime
    ) -> None: ...

    async def fail(self, game_id: UUID, failure: ReportFailure) -> None: ...

    async def edit(
        self, game_id: UUID, text: WrittenReport, revision: int, now: datetime
    ) -> bool: ...

    async def delete_game(self, game_id: UUID) -> bool: ...


class Writer(Protocol):
    """Service qui rédige le résumé."""

    async def write(self, transcript: str) -> WrittenReport: ...


class GmDirectory(Protocol):
    """Accès au compte du MJ, seul destinataire des résumés."""

    async def get_gm(self) -> Account | None: ...


class ReportBroadcaster(Protocol):
    """Signale un changement des résumés ; l'historique ouvert les relit."""

    async def reports_changed(self, recipients: set[UUID]) -> None: ...


@dataclass(frozen=True, slots=True)
class GameDetails:
    """Partie terminée et joueurs présents."""

    game: PlayedGame
    participants: list[Participant]


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ReportService:
    """Rédige les résumés et les remet au MJ. Les droits sont contrôlés par les routes.

    Args:
        reports: accès aux parties terminées.
        writer: service de rédaction.
        accounts: accès au compte du MJ.
        broadcaster: diffusion du changement au MJ.
        now: horloge, remplacée par les tests.
        last_clips_seconds: attente avant de lire les paroles d'une partie arrêtée.
        retry_seconds: attentes successives après un échec passager.
    """

    def __init__(
        self,
        reports: ReportStore,
        writer: Writer,
        accounts: GmDirectory,
        broadcaster: ReportBroadcaster,
        now: Callable[[], datetime] = _utc_now,
        last_clips_seconds: float = _LAST_CLIPS_SECONDS,
        retry_seconds: Sequence[float] = _RETRY_SECONDS,
    ) -> None:
        self._reports = reports
        self._writer = writer
        self._accounts = accounts
        self._broadcaster = broadcaster
        self._now = now
        self._last_clips_seconds = last_clips_seconds
        self._retry_seconds = tuple(retry_seconds)
        self._tasks: dict[UUID, asyncio.Task[None]] = {}

    async def game_ended(self, game_id: UUID) -> None:
        """Lance le résumé d'une partie qui vient de s'arrêter.

        Une panne est journalisée : la partie est bien arrêtée, et le MJ peut
        demander le résumé plus tard.
        """
        try:
            await self._reports.begin(game_id)
            self._start(game_id, self._last_clips_seconds)
            await self.notify()
        except Exception:
            logger.exception("Résumé non lancé à l'arrêt de la partie")

    async def resume(self) -> None:
        """Reprend, au démarrage du serveur, les résumés interrompus."""
        for game_id in await self._reports.writing():
            self._start(game_id, self._last_clips_seconds)

    def close(self) -> None:
        """Interrompt les rédactions en cours ; elles reprendront au prochain démarrage."""
        for task in self._tasks.values():
            task.cancel()

    async def list_games(self) -> list[PlayedGame]:
        """Retourne les parties terminées, la plus récente d'abord."""
        return await self._reports.list_games()

    async def details(self, game_id: UUID) -> GameDetails:
        """Retourne une partie terminée.

        Raises:
            AppError: ``not_found`` si elle n'existe pas ou n'est pas terminée.
        """
        game = await self._reports.get_game(game_id)
        if game is None:
            raise _not_found()
        return GameDetails(game, await self._reports.participants(game_id))

    async def rewrite(self, game_id: UUID) -> None:
        """Demande un nouveau résumé, qui remplacera le texte actuel.

        Sans effet si une rédaction est déjà en cours.

        Raises:
            AppError: ``not_found`` pour une partie inconnue.
        """
        if await self._reports.get_game(game_id) is None:
            raise _not_found()
        if game_id in self._tasks:
            return
        await self._reports.begin(game_id)
        self._start(game_id, 0)
        await self.notify()

    async def edit(self, game_id: UUID, text: WrittenReport, revision: int) -> None:
        """Enregistre la correction du MJ.

        Args:
            revision: révision affichée quand le MJ a commencé à écrire.

        Raises:
            AppError: ``not_found`` pour une partie inconnue, ``edit_conflict`` si
                le texte a changé entre-temps.
        """
        if await self._reports.get_game(game_id) is None:
            raise _not_found()
        if not await self._reports.edit(game_id, text, revision, self._now()):
            raise AppError(ErrorCode.EDIT_CONFLICT, "Le résumé a changé.", status_code=409)
        await self.notify()

    async def delete(self, game_id: UUID) -> None:
        """Supprime définitivement une partie terminée.

        Raises:
            AppError: ``not_found`` si elle n'existe pas ou n'est pas terminée.
        """
        if not await self._reports.delete_game(game_id):
            raise _not_found()
        task = self._tasks.get(game_id)
        if task is not None:
            task.cancel()
        await self.notify()

    async def pdf(self, game_id: UUID) -> bytes:
        """Met en page le résumé.

        Raises:
            AppError: ``not_found`` sans résumé à lire.
        """
        details = await self.details(game_id)
        report = details.game.report
        if report is None or not report.body or report.status is ReportStatus.WRITING:
            raise _not_found()
        return await asyncio.to_thread(render_pdf, details.game, report, details.participants)

    def _start(self, game_id: UUID, delay: float) -> None:
        task = asyncio.create_task(self._write(game_id, delay))
        self._tasks[game_id] = task
        task.add_done_callback(lambda _done: self._tasks.pop(game_id, None))

    async def _write(self, game_id: UUID, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
            await self._write_now(game_id)
        except WritingNotConfiguredError:
            await self._reports.fail(game_id, ReportFailure.NOT_CONFIGURED)
        except WritingBusyError:
            await self._reports.fail(game_id, ReportFailure.BUSY)
        except Exception as exc:
            if not isinstance(exc, WritingError):
                logger.exception("Résumé interrompu")
            await self._reports.fail(game_id, ReportFailure.UNAVAILABLE)
        await self.notify()

    async def _write_now(self, game_id: UUID) -> None:
        game = await self._reports.get_game(game_id)
        if game is None:
            return
        lines = await self._reports.utterances(game_id)
        document = transcript(
            Game(game.id, game.started_at, game.ended_at),
            await self._reports.participants(game_id),
            lines,
        )
        written = await self._ask(document) if lines else None
        await self._reports.finish(game_id, document, written, self._now())

    async def _ask(self, document: str) -> WrittenReport:
        for seconds in self._retry_seconds:
            try:
                return await self._writer.write(document)
            except WritingNotConfiguredError:
                raise
            except WritingError:
                await asyncio.sleep(seconds)
        return await self._writer.write(document)

    async def notify(self) -> None:
        """Signale au MJ que l'historique a changé."""
        gm = await self._accounts.get_gm()
        if gm is not None:
            await self._broadcaster.reports_changed({gm.id})


def _not_found() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "Partie ou résumé introuvable.", status_code=404)

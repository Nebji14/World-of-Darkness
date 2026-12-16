"""Doublures des résumés : dépôt en mémoire et rédaction simulée."""

from dataclasses import replace
from datetime import datetime
from uuid import UUID

from app.domain.accounts import Role
from app.domain.reports import (
    Participant,
    PlayedGame,
    Report,
    ReportFailure,
    ReportStatus,
    Utterance,
    WrittenReport,
)
from tests.fake_games import FakeGameStore, FakeSpeechStore
from tests.fakes import FakeAccountStore


class FakeReportStore:
    """Résumés gardés en mémoire, à partir des parties et des paroles simulées."""

    def __init__(
        self, games: FakeGameStore, speech: FakeSpeechStore, accounts: FakeAccountStore
    ) -> None:
        self._games = games
        self._speech = speech
        self._accounts = accounts
        self.reports: dict[UUID, Report] = {}
        self.transcripts: dict[UUID, str] = {}

    async def list_games(self) -> list[PlayedGame]:
        return [
            PlayedGame(
                g.id,
                g.started_at,
                g.ended_at,
                len(self._games.attendance.get(g.id, [])),
                self.reports.get(g.id),
            )
            for g in reversed(self._games.games)
            if g.ended_at is not None
        ]

    async def get_game(self, game_id: UUID) -> PlayedGame | None:
        return next((g for g in await self.list_games() if g.id == game_id), None)

    async def participants(self, game_id: UUID) -> list[Participant]:
        return [
            Participant(
                self._name(p.account_id), None, ((p.arrived_at, p.left_at or p.arrived_at),)
            )
            for p in self._games.attendance.get(game_id, [])
        ]

    async def utterances(self, game_id: UUID) -> list[Utterance]:
        return [
            Utterance(
                line.spoken_at,
                self._name(account_id),
                None,
                self._accounts.accounts[account_id].role is Role.GM,
                line.text,
            )
            for account_id, lines in self._speech.clips.values()
            for line in lines
        ]

    async def writing(self) -> list[UUID]:
        return [key for key, r in self.reports.items() if r.status is ReportStatus.WRITING]

    async def begin(self, game_id: UUID) -> None:
        current = self.reports.get(game_id, Report(ReportStatus.WRITING))
        self.reports[game_id] = replace(current, status=ReportStatus.WRITING, failure=None)

    async def finish(
        self, game_id: UUID, transcript: str, written: WrittenReport | None, now: datetime
    ) -> None:
        current = self.reports[game_id]
        self.transcripts[game_id] = transcript
        self.reports[game_id] = Report(
            ReportStatus.READY if written else ReportStatus.EMPTY,
            None,
            written.title if written else current.title,
            written.body if written else current.body,
            current.revision + 1,
        )

    async def fail(self, game_id: UUID, failure: ReportFailure) -> None:
        self.reports[game_id] = replace(
            self.reports[game_id], status=ReportStatus.FAILED, failure=failure
        )

    async def edit(self, game_id: UUID, text: WrittenReport, revision: int, now: datetime) -> bool:
        current = self.reports.get(game_id)
        if current is None or current.revision != revision:
            return False
        self.reports[game_id] = Report(
            ReportStatus.READY, None, text.title, text.body, revision + 1
        )
        return True

    async def delete_game(self, game_id: UUID) -> bool:
        if await self.get_game(game_id) is None:
            return False
        self._games.games = [g for g in self._games.games if g.id != game_id]
        self.reports.pop(game_id, None)
        return True

    def _name(self, account_id: UUID | None) -> str | None:
        account = self._accounts.accounts.get(account_id) if account_id else None
        return account.display_name if account else None


class FakeWriter:
    """Rend toujours le même résumé ; ``failures`` contient les échecs à simuler d'abord."""

    def __init__(self) -> None:
        self.received: list[str] = []
        self.failures: list[Exception] = []

    async def write(self, transcript: str) -> WrittenReport:
        self.received.append(transcript)
        if self.failures:
            raise self.failures.pop(0)
        return WrittenReport("La crypte", "## La descente\n\nIsaac **ouvre** la crypte.")

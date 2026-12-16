"""Doublures des résumés : dépôt en mémoire et rédaction simulée."""

from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

from app.domain.accounts import Role
from app.domain.reports import (
    GameFolder,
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
        self.filed: dict[UUID, UUID | None] = {}

    async def list_games(self) -> list[PlayedGame]:
        return [
            PlayedGame(
                g.id,
                g.started_at,
                g.ended_at,
                len(self._games.attendance.get(g.id, [])),
                self.reports.get(g.id),
                self.filed.get(g.id),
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


class FakeGameFolderStore:
    """Dossiers gardés en mémoire ; le rangement est noté dans le dépôt des résumés."""

    def __init__(self, reports: FakeReportStore) -> None:
        self._reports = reports
        self._names: dict[UUID, str] = {}

    async def list_folders(self) -> list[GameFolder]:
        return [GameFolder(key, name) for key, name in self._names.items()]

    async def create(self, name: str) -> UUID:
        folder_id = uuid4()
        self._names[folder_id] = name
        return folder_id

    async def rename(self, folder_id: UUID, name: str) -> bool:
        if folder_id not in self._names:
            return False
        self._names[folder_id] = name
        return True

    async def delete(self, folder_id: UUID) -> bool:
        filed = self._reports.filed
        self._reports.filed = {g: None if f == folder_id else f for g, f in filed.items()}
        return self._names.pop(folder_id, None) is not None

    async def file_game(self, game_id: UUID, folder_id: UUID | None) -> bool:
        known = folder_id is None or folder_id in self._names
        if not known or await self._reports.get_game(game_id) is None:
            return False
        self._reports.filed[game_id] = folder_id
        return True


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

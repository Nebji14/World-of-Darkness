"""Doublure en mémoire du dépôt des parties, et horloge réglable."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.domain.games import Attendance, AttendanceChanges, Game


class FakeNow:
    """Heure avancée à la main."""

    def __init__(self) -> None:
        self.value = datetime(2026, 12, 16, 20, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.value

    def advance(self, minutes: float) -> None:
        self.value += timedelta(minutes=minutes)


class FakeGameStore:
    """Parties et passages gardés en mémoire ; ``broken`` simule une panne de la base."""

    def __init__(self) -> None:
        self.games: list[Game] = []
        self.attendance: dict[UUID, list[Attendance]] = {}
        self.broken = False

    async def current(self) -> Game | None:
        if self.broken:
            raise ConnectionError
        return next((game for game in self.games if game.ended_at is None), None)

    async def start(self, now: datetime) -> bool:
        if await self.current() is not None:
            return False
        self.games.append(Game(uuid4(), now))
        return True

    async def end(self, game_id: UUID, now: datetime) -> None:
        self.games = [replace(g, ended_at=now) if g.id == game_id else g for g in self.games]
        self.attendance[game_id] = [
            p if p.left_at else replace(p, left_at=now) for p in self.attendance.get(game_id, [])
        ]

    async def latest_attendance(self, game_id: UUID) -> list[Attendance]:
        return list({p.account_id: p for p in self.attendance.get(game_id, [])}.values())

    async def apply_attendance(
        self, game_id: UUID, changes: AttendanceChanges, now: datetime
    ) -> None:
        passages = [
            replace(p, left_at=now)
            if p.id in changes.left
            else replace(p, left_at=None)
            if p.id in changes.resumed
            else p
            for p in self.attendance.get(game_id, [])
        ]
        passages += [Attendance(uuid4(), account, now, None) for account in changes.arrived]
        self.attendance[game_id] = passages

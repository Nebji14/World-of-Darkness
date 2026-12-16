"""Accès aux données des parties et de la présence des joueurs."""

from datetime import datetime
from uuid import UUID

import asyncpg

from app.domain.games import Attendance, AttendanceChanges, Game

_SELECT = "select id, started_at, ended_at, recording_paused_at from game"


class PgGameRepository:
    """Dépôt des parties sur PostgreSQL.

    Args:
        pool: pool de connexions asyncpg.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def current(self) -> Game | None:
        """Retourne la partie en cours."""
        return _game(await self._pool.fetchrow(f"{_SELECT} where ended_at is null"))

    async def get(self, game_id: UUID) -> Game | None:
        """Retourne une partie, terminée ou non."""
        return _game(await self._pool.fetchrow(f"{_SELECT} where id = $1", game_id))

    async def set_recording_paused(self, game_id: UUID, paused_at: datetime | None) -> None:
        """Suspend l'enregistrement d'une partie, ou le relance avec ``None``."""
        await self._pool.execute(
            "update game set recording_paused_at = $2 where id = $1", game_id, paused_at
        )

    async def start(self, now: datetime) -> bool:
        """Ouvre une partie ; ``False`` si une autre est déjà en cours."""
        created = await self._pool.fetchval(
            "insert into game (started_at) values ($1) on conflict do nothing returning id", now
        )
        return created is not None

    async def end(self, game_id: UUID, now: datetime) -> None:
        """Termine une partie et les passages encore ouverts."""
        async with self._pool.acquire() as connection, connection.transaction():
            await connection.execute(
                "update game_attendance set left_at = greatest($2, arrived_at) "
                "where game_id = $1 and left_at is null",
                game_id,
                now,
            )
            await connection.execute(
                "update game set ended_at = greatest($2, started_at) "
                "where id = $1 and ended_at is null",
                game_id,
                now,
            )

    async def latest_attendance(self, game_id: UUID) -> list[Attendance]:
        """Retourne le dernier passage de chaque joueur dans une partie."""
        rows = await self._pool.fetch(
            """
            select distinct on (account_id) id, account_id, arrived_at, left_at
            from game_attendance
            where game_id = $1
            order by account_id, arrived_at desc
            """,
            game_id,
        )
        return [
            Attendance(row["id"], row["account_id"], row["arrived_at"], row["left_at"])
            for row in rows
        ]

    async def apply_attendance(
        self, game_id: UUID, changes: AttendanceChanges, now: datetime
    ) -> None:
        """Enregistre les arrivées, les retours et les départs d'une partie."""
        async with self._pool.acquire() as connection, connection.transaction():
            await connection.execute(
                "update game_attendance set left_at = greatest($2, arrived_at) "
                "where id = any($1::uuid[])",
                list(changes.left),
                now,
            )
            await connection.execute(
                "update game_attendance set left_at = null where id = any($1::uuid[])",
                list(changes.resumed),
            )
            await connection.execute(
                "insert into game_attendance (game_id, account_id, arrived_at) "
                "select $1::uuid, unnest($2::uuid[]), $3::timestamptz",
                game_id,
                list(changes.arrived),
                now,
            )


def _game(row: asyncpg.Record | None) -> Game | None:
    if row is None:
        return None
    return Game(row["id"], row["started_at"], row["ended_at"], row["recording_paused_at"])

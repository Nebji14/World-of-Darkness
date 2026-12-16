"""Accès aux données des parties terminées et de leur résumé."""

from datetime import datetime
from uuid import UUID

import asyncpg

from app.domain.reports import (
    Participant,
    PlayedGame,
    Report,
    ReportFailure,
    ReportStatus,
    Utterance,
    WrittenReport,
)

_SELECT = """
    select g.id, g.started_at, g.ended_at, g.folder_id,
           r.status, r.failure, r.title, r.body, r.revision,
           (select count(distinct coalesce(a.account_id, a.id))
              from game_attendance a where a.game_id = g.id) as players
    from game g
    left join game_report r on r.game_id = g.id
    where g.ended_at is not null
"""
# Personnage joué aujourd'hui par le compte : il n'est pas mémorisé par partie.
_CHARACTER = """
    left join account p on p.id = {account}
    left join character_sheet s on s.character_id = p.played_character_id and s.is_main
"""


class PgReportRepository:
    """Dépôt des résumés sur PostgreSQL.

    Args:
        pool: pool de connexions asyncpg.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def list_games(self) -> list[PlayedGame]:
        """Retourne les parties terminées, la plus récente d'abord."""
        return [
            _game(row) for row in await self._pool.fetch(f"{_SELECT} order by g.started_at desc")
        ]

    async def get_game(self, game_id: UUID) -> PlayedGame | None:
        """Retourne une partie terminée."""
        row = await self._pool.fetchrow(f"{_SELECT} and g.id = $1", game_id)
        return _game(row) if row else None

    async def participants(self, game_id: UUID) -> list[Participant]:
        """Retourne les joueurs d'une partie terminée, par ordre d'arrivée."""
        rows = await self._pool.fetch(
            f"""
            select p.display_name, s.name as character,
                   array_agg(a.arrived_at order by a.arrived_at) as arrivals,
                   array_agg(coalesce(a.left_at, a.arrived_at) order by a.arrived_at) as departures
            from game_attendance a
            {_CHARACTER.format(account="a.account_id")}
            where a.game_id = $1
            group by coalesce(a.account_id, a.id), p.display_name, s.name
            order by min(a.arrived_at)
            """,  # noqa: S608
            game_id,
        )
        return [
            Participant(
                row["display_name"],
                row["character"],
                tuple(zip(row["arrivals"], row["departures"], strict=True)),
            )
            for row in rows
        ]

    async def utterances(self, game_id: UUID) -> list[Utterance]:
        """Retourne les paroles d'une partie, dans l'ordre."""
        rows = await self._pool.fetch(
            f"""
            select l.spoken_at, l.body, p.display_name, p.role, s.name as character
            from game_speech l
            {_CHARACTER.format(account="l.account_id")}
            where l.game_id = $1
            order by l.spoken_at, l.clip_id, l.position
            """,  # noqa: S608
            game_id,
        )
        return [
            Utterance(
                row["spoken_at"],
                row["display_name"],
                row["character"],
                row["role"] == "gm",
                row["body"],
            )
            for row in rows
        ]

    async def writing(self) -> list[UUID]:
        """Retourne les parties dont le résumé est en cours de rédaction."""
        rows = await self._pool.fetch("select game_id from game_report where status = 'writing'")
        return [row["game_id"] for row in rows]

    async def begin(self, game_id: UUID) -> None:
        """Note qu'un résumé est en cours ; le texte précédent reste en place."""
        await self._pool.execute(
            """
            insert into game_report (game_id) values ($1)
            on conflict (game_id) do update set status = 'writing', failure = null
            """,
            game_id,
        )

    async def finish(
        self, game_id: UUID, transcript: str, written: WrittenReport | None, now: datetime
    ) -> None:
        """Enregistre le résumé rédigé ; ``None`` si la partie n'a aucune parole."""
        await self._pool.execute(
            """
            update game_report
            set status = case when $3::text is null then 'empty' else 'ready' end,
                transcript = $2, title = coalesce($3, title), body = coalesce($4, body),
                revision = revision + 1, updated_at = $5
            where game_id = $1 and status = 'writing'
            """,
            game_id,
            transcript,
            written.title if written else None,
            written.body if written else None,
            now,
        )

    async def fail(self, game_id: UUID, failure: ReportFailure) -> None:
        """Note que la rédaction a échoué."""
        await self._pool.execute(
            "update game_report set status = 'failed', failure = $2 "
            "where game_id = $1 and status = 'writing'",
            game_id,
            failure.value,
        )

    async def edit(self, game_id: UUID, text: WrittenReport, revision: int, now: datetime) -> bool:
        """Remplace le texte ; ``False`` s'il a changé depuis la révision lue."""
        updated = await self._pool.fetchval(
            """
            update game_report
            set status = 'ready', failure = null, title = $2, body = $3,
                revision = revision + 1, updated_at = $5
            where game_id = $1 and revision = $4 and status <> 'writing'
            returning game_id
            """,
            game_id,
            text.title,
            text.body,
            revision,
            now,
        )
        return updated is not None

    async def delete_game(self, game_id: UUID) -> bool:
        """Supprime une partie terminée, ses paroles et son résumé."""
        deleted = await self._pool.fetchval(
            "delete from game where id = $1 and ended_at is not null returning id", game_id
        )
        return deleted is not None


def _game(row: asyncpg.Record) -> PlayedGame:
    report = None
    if row["status"] is not None:
        report = Report(
            ReportStatus(row["status"]),
            ReportFailure(row["failure"]) if row["failure"] else None,
            row["title"],
            row["body"],
            row["revision"],
        )
    return PlayedGame(
        row["id"], row["started_at"], row["ended_at"], row["players"], report, row["folder_id"]
    )

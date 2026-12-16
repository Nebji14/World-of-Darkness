"""Accès aux données des paroles transcrites."""

from uuid import UUID

import asyncpg

from app.domain.speech import SpokenLine


class PgSpeechRepository:
    """Dépôt des paroles sur PostgreSQL.

    Args:
        pool: pool de connexions asyncpg.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def add(
        self, game_id: UUID, account_id: UUID, clip_id: UUID, lines: list[SpokenLine]
    ) -> None:
        """Enregistre les phrases d'un extrait ; sans effet s'il l'est déjà."""
        await self._pool.execute(
            """
            insert into game_speech (game_id, account_id, clip_id, position, spoken_at, body)
            select $1::uuid, $2::uuid, $3::uuid, line.position, line.spoken_at, line.body
            from unnest($4::timestamptz[], $5::text[])
                with ordinality as line (spoken_at, body, position)
            on conflict (clip_id, position) do nothing
            """,
            game_id,
            account_id,
            clip_id,
            [line.spoken_at for line in lines],
            [line.text for line in lines],
        )

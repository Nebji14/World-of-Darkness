"""Accès aux données des échanges privés : liste et état de lecture."""

from uuid import UUID

import asyncpg

from app.domain.accounts import Role
from app.domain.chat import PrivateThread


class PgPrivateThreadRepository:
    """Dépôt des échanges privés sur PostgreSQL.

    Args:
        pool: pool de connexions asyncpg.
    """

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def list_for(self, viewer_id: UUID) -> list[PrivateThread]:
        """Retourne les échanges d'un participant, du plus récent au plus ancien."""
        rows = await self._pool.fetch(
            """
            with mine as (
                select case when author_id = $1 then recipient_id else author_id end as peer_id,
                       author_id, position, deleted_at
                from chat_message
                where channel = 'private' and (author_id = $1 or recipient_id = $1)
            )
            select mine.peer_id, peer.display_name, peer.role,
                   max(mine.position) as last_position,
                   count(*) filter (
                       where mine.author_id = mine.peer_id
                         and mine.deleted_at is null
                         and mine.position > coalesce(seen.last_position, 0)
                   ) as unread
            from mine
            join account peer on peer.id = mine.peer_id
            left join chat_private_read seen
                on seen.account_id = $1 and seen.peer_id = mine.peer_id
            group by mine.peer_id, peer.display_name, peer.role
            order by max(mine.position) desc
            """,
            viewer_id,
        )
        return [
            PrivateThread(
                peer_id=row["peer_id"],
                peer_name=row["display_name"],
                peer_role=Role(row["role"]),
                last_position=row["last_position"],
                unread=row["unread"],
            )
            for row in rows
        ]

    async def mark_read(self, viewer_id: UUID, peer_id: UUID, position: int) -> None:
        """Retient que l'échange est lu jusqu'à ``position`` ; ne revient jamais en arrière.

        Le rang retenu est celui d'un message réel de l'échange : sans message,
        rien n'est enregistré.
        """
        await self._pool.execute(
            """
            insert into chat_private_read (account_id, peer_id, last_position)
            select $1::uuid, $2::uuid, max(position)
            from chat_message
            where channel = 'private'
              and least(author_id, recipient_id) = least($1::uuid, $2::uuid)
              and greatest(author_id, recipient_id) = greatest($1::uuid, $2::uuid)
              and position <= $3
            having max(position) is not null
            on conflict (account_id, peer_id) do update
            set last_position = greatest(chat_private_read.last_position, excluded.last_position)
            """,
            viewer_id,
            peer_id,
            position,
        )

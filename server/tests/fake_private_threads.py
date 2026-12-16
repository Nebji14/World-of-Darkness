"""Doublure en mémoire du dépôt des échanges privés."""

from uuid import UUID

from app.domain.chat import Channel, ChatMessage, PrivateThread
from tests.fakes import FakeAccountStore, FakeMessageStore


class FakePrivateThreadStore:
    """Déduit les échanges des messages de ``FakeMessageStore``."""

    def __init__(self, messages: FakeMessageStore, accounts: FakeAccountStore) -> None:
        self._messages = messages
        self._accounts = accounts
        self._read: dict[tuple[UUID, UUID], int] = {}

    def _between(self, viewer_id: UUID, peer_id: UUID) -> list[ChatMessage]:
        return [
            message
            for message in self._messages.messages.values()
            if message.channel is Channel.PRIVATE
            and {message.author_id, message.recipient_id} == {viewer_id, peer_id}
        ]

    async def list_for(self, viewer_id: UUID) -> list[PrivateThread]:
        threads = []
        for peer in self._accounts.accounts.values():
            messages = self._between(viewer_id, peer.id)
            if peer.id == viewer_id or not messages:
                continue
            seen = self._read.get((viewer_id, peer.id), 0)
            unread = [
                m
                for m in messages
                if m.author_id == peer.id and not m.is_deleted and m.position > seen
            ]
            threads.append(
                PrivateThread(
                    peer_id=peer.id,
                    peer_name=peer.display_name,
                    peer_role=peer.role,
                    last_position=max(m.position for m in messages),
                    unread=len(unread),
                )
            )
        return sorted(threads, key=lambda thread: thread.last_position, reverse=True)

    async def mark_read(self, viewer_id: UUID, peer_id: UUID, position: int) -> None:
        read = [m.position for m in self._between(viewer_id, peer_id) if m.position <= position]
        if read:
            key = (viewer_id, peer_id)
            self._read[key] = max(self._read.get(key, 0), *read)

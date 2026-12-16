"""Registre des connexions temps réel et diffusion des événements.

Chaque événement est un objet JSON ``{"type": ..., "data": ...}``. L'état de
la table et le chat partent vers toutes les connexions authentifiées ; un
changement de personnage ne part que vers ceux qui peuvent consulter sa fiche.
"""

import asyncio
import logging
from typing import Any
from uuid import UUID

from fastapi import WebSocket

from app.domain.accounts import Account
from app.domain.chat import Channel, ChatMessage
from app.realtime.codes import CLOSE_TABLE_FULL, CLOSE_UNAUTHENTICATED
from app.schemas.chat import MessageResponse
from app.schemas.music import NowPlayingResponse
from app.schemas.table import TableStateResponse
from app.services.music import NowPlaying
from app.services.table import TableState

logger = logging.getLogger(__name__)

EVENT_TABLE_STATE = "table.state"
EVENT_CHAT_MESSAGE = "chat.message"
EVENT_ACCOUNT_CHANGED = "account.changed"
EVENT_ACCOUNT_REMOVED = "account.removed"
EVENT_CHARACTER_CHANGED = "character.changed"
EVENT_IMAGES_CHANGED = "images.changed"
EVENT_NPCS_CHANGED = "npcs.changed"
EVENT_DICE_ROLL = "dice.roll"
EVENT_DICE_HEARD = "dice.heard"
EVENT_MUSIC_CHANGED = "music.changed"
EVENT_PLAYLISTS_CHANGED = "playlists.changed"
EVENT_INITIATIVE_CHANGED = "initiative.changed"
EVENT_GAME_CHANGED = "game.changed"
EVENT_REPORTS_CHANGED = "reports.changed"

__all__ = ["CLOSE_TABLE_FULL", "CLOSE_UNAUTHENTICATED", "ConnectionHub"]

_SEND_TIMEOUT_SECONDS = 5.0


class ConnectionHub:
    """Connexions WebSocket authentifiées, regroupées par compte.

    Implémente les contrats de diffusion attendus par les services
    (``TableBroadcaster``, ``ChatBroadcaster``, ``CharacterBroadcaster``).
    """

    def __init__(self) -> None:
        self._connections: dict[WebSocket, UUID] = {}

    def add(self, account_id: UUID, websocket: WebSocket) -> None:
        """Enregistre une connexion authentifiée."""
        self._connections[websocket] = account_id

    def remove(self, websocket: WebSocket) -> None:
        """Oublie une connexion. Sans effet si elle n'est pas enregistrée."""
        self._connections.pop(websocket, None)

    async def table_changed(self, state: TableState) -> None:
        """Diffuse l'état de présence de la table."""
        await self._broadcast(
            EVENT_TABLE_STATE, TableStateResponse.from_state(state).model_dump(mode="json")
        )

    async def account_changed(self, account: Account) -> None:
        """Diffuse le nom affiché d'un participant dont le compte a changé."""
        await self._broadcast(
            EVENT_ACCOUNT_CHANGED,
            {"account_id": str(account.id), "display_name": account.display_name},
        )

    async def account_removed(self, account_id: UUID) -> None:
        """Signale un compte supprimé : son nom disparaît des messages déjà affichés."""
        await self._broadcast(EVENT_ACCOUNT_REMOVED, {"account_id": str(account_id)})

    async def message_changed(self, message: ChatMessage) -> None:
        """Diffuse un message créé, modifié ou supprimé ; un message privé ne part
        qu'à ses deux participants."""
        data = MessageResponse.from_message(message).model_dump(mode="json")
        if message.channel is not Channel.PRIVATE:
            await self._broadcast(EVENT_CHAT_MESSAGE, data)
            return
        participants = {message.author_id, message.recipient_id}
        payload = {"type": EVENT_CHAT_MESSAGE, "data": data}
        targets = [ws for ws, owner in self._connections.items() if owner in participants]
        await asyncio.gather(*(self._send(ws, payload) for ws in targets))

    async def character_changed(self, character_id: UUID, recipients: set[UUID]) -> None:
        """Signale à ``recipients`` qu'un personnage a changé ou a été supprimé.

        L'événement ne porte que l'identifiant : la fiche se relit par l'API,
        qui applique les droits de chaque lecteur.
        """
        payload = {"type": EVENT_CHARACTER_CHANGED, "data": {"character_id": str(character_id)}}
        targets = [ws for ws, owner in self._connections.items() if owner in recipients]
        await asyncio.gather(*(self._send(ws, payload) for ws in targets))

    async def images_changed(self) -> None:
        """Signale à tous un changement des images de la table ou de la bibliothèque.

        L'événement ne porte aucune donnée : chacun relit la scène par l'API,
        qui produit des liens de lecture signés.
        """
        await self._broadcast(EVENT_IMAGES_CHANGED, {})

    async def npcs_changed(self, recipients: set[UUID]) -> None:
        """Signale au MJ un changement de la liste des PNJ ou des catégories.

        L'événement ne porte aucune donnée : l'outil PNJ relit la liste par l'API.
        """
        payload: dict[str, Any] = {"type": EVENT_NPCS_CHANGED, "data": {}}
        targets = [ws for ws, owner in self._connections.items() if owner in recipients]
        await asyncio.gather(*(self._send(ws, payload) for ws in targets))

    async def dice_rolled(self, data: dict[str, Any], recipients: set[UUID] | None) -> None:
        """Diffuse une vague de dés : à tous, ou aux seuls ``recipients`` (jet secret du MJ)."""
        if recipients is None:
            await self._broadcast(EVENT_DICE_ROLL, data)
            return
        payload = {"type": EVENT_DICE_ROLL, "data": data}
        targets = [ws for ws, owner in self._connections.items() if owner in recipients]
        await asyncio.gather(*(self._send(ws, payload) for ws in targets))

    async def dice_heard(self, dice: int, excluded: set[UUID]) -> None:
        """Fait entendre un jet secret à ceux qui ne le voient pas : seul le nombre de dés part."""
        payload = {"type": EVENT_DICE_HEARD, "data": {"dice": dice}}
        targets = [ws for ws, owner in self._connections.items() if owner not in excluded]
        await asyncio.gather(*(self._send(ws, payload) for ws in targets))

    async def music_changed(self, now: NowPlaying) -> None:
        """Diffuse la lecture en cours ; la file du MJ n'en fait pas partie."""
        await self._broadcast(
            EVENT_MUSIC_CHANGED, NowPlayingResponse.from_now(now).model_dump(mode="json")
        )

    async def initiative_changed(self) -> None:
        """Signale un changement de l'encart d'initiative, sans donnée : chacun le relit."""
        await self._broadcast(EVENT_INITIATIVE_CHANGED, {})

    async def game_changed(self) -> None:
        """Signale le début ou la fin d'une partie, sans donnée : chacun relit l'état."""
        await self._broadcast(EVENT_GAME_CHANGED, {})

    async def reports_changed(self, recipients: set[UUID]) -> None:
        """Signale au MJ un changement des résumés, sans donnée : l'historique les relit."""
        payload: dict[str, Any] = {"type": EVENT_REPORTS_CHANGED, "data": {}}
        targets = [ws for ws, owner in self._connections.items() if owner in recipients]
        await asyncio.gather(*(self._send(ws, payload) for ws in targets))

    async def playlists_changed(self) -> None:
        """Signale un changement des playlists, sans donnée : l'outil du MJ les relit."""
        await self._broadcast(EVENT_PLAYLISTS_CHANGED, {})

    async def close_account(self, account_id: UUID, code: int) -> None:
        """Ferme toutes les connexions d'un compte, fenêtres détachées comprises (déconnexion)."""
        targets = [ws for ws, owner in self._connections.items() if owner == account_id]
        await asyncio.gather(*(self._close(ws, code) for ws in targets))

    async def _broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        payload = {"type": event_type, "data": data}
        await asyncio.gather(*(self._send(ws, payload) for ws in list(self._connections)))

    async def _send(self, websocket: WebSocket, payload: dict[str, Any]) -> None:
        """Envoie un événement. Une connexion qui ne répond plus est abandonnée.

        La boucle de lecture de cette connexion constate ensuite la fermeture et
        signale le départ du participant.
        """
        try:
            await asyncio.wait_for(websocket.send_json(payload), _SEND_TIMEOUT_SECONDS)
        except Exception:
            logger.info("Connexion temps réel abandonnée : envoi impossible")
            self.remove(websocket)
            await self._close(websocket, 1011)

    async def _close(self, websocket: WebSocket, code: int) -> None:
        """Ferme une connexion sans échouer si elle l'est déjà."""
        try:
            await websocket.close(code=code)
        except Exception:
            logger.debug("Connexion temps réel déjà fermée")

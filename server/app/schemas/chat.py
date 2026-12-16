"""Modèles d'entrée et de sortie du chat général."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.accounts import Role
from app.domain.chat import MESSAGE_MAX_LENGTH, Channel, ChatMessage, Notice, PrivateThread

# Plus grand rang que la base sait stocker.
POSITION_MAX = 2**63 - 1


class SendMessageRequest(BaseModel):
    """Envoi d'un message.

    Attributs:
        client_token: jeton choisi par le client pour cet envoi ; le même jeton
            est renvoyé lors d'une nouvelle tentative après une coupure.
        body: texte du message, espaces de début et de fin retirés.
        channel: rubrique où écrire ; la table par défaut.
        recipient_id: destinataire d'un message privé.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    client_token: UUID
    body: str = Field(min_length=1, max_length=MESSAGE_MAX_LENGTH)
    channel: Channel = Channel.TABLE
    recipient_id: UUID | None = None


class EditMessageRequest(BaseModel):
    """Nouveau texte d'un message."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=MESSAGE_MAX_LENGTH)


class MessageAuthor(BaseModel):
    """Auteur d'un message ; sans identifiant ni nom si son compte a été supprimé."""

    id: UUID | None
    display_name: str
    role: Role


class MessageResponse(BaseModel):
    """Message tel qu'il est exposé au client.

    Attributs:
        body: ``None`` pour un message supprimé.
        edited: le message a été modifié (mention « (modifié) » visible par tous).
        deleted_by: rôle de qui a supprimé le message, ``None`` s'il ne l'est pas.
        roll: détail d'un jet de dés, ``None`` pour un message ordinaire ou supprimé.
        notice: annonce du départ d'un joueur, ``None`` pour un message ordinaire.
        channel: rubrique du message.
        pinned: épinglé par le MJ pour toute la table.
        recipient_id: destinataire d'un message privé.
    """

    id: UUID
    position: int
    author: MessageAuthor
    body: str | None
    sent_at: datetime
    edited: bool
    deleted_by: Literal["player", "gm"] | None
    roll: dict[str, Any] | None = None
    notice: Notice | None = None
    channel: Channel = Channel.TABLE
    pinned: bool = False
    recipient_id: UUID | None = None

    @classmethod
    def from_message(cls, message: ChatMessage) -> "MessageResponse":
        """Projette un message du domaine vers sa représentation publique."""
        return cls(
            id=message.id,
            position=message.position,
            author=MessageAuthor(
                id=message.author_id,
                display_name=message.author_name,
                role=message.author_role,
            ),
            body=message.body,
            sent_at=message.sent_at,
            edited=message.edited_at is not None and not message.is_deleted,
            deleted_by=message.deleted_by_role.value if message.deleted_by_role else None,
            roll=None if message.is_deleted else message.roll,
            notice=message.notice,
            channel=message.channel,
            pinned=message.pinned,
            recipient_id=message.recipient_id,
        )


class HistoryResponse(BaseModel):
    """Page d'historique, dans l'ordre chronologique."""

    messages: list[MessageResponse]
    has_more: bool


class PrivateThreadResponse(BaseModel):
    """Échange privé du lecteur, avec le nombre de messages qu'il n'a pas lus."""

    peer_id: UUID
    peer_name: str
    peer_role: Role
    last_position: int
    unread: int

    @classmethod
    def from_thread(cls, thread: PrivateThread) -> "PrivateThreadResponse":
        """Projette un échange du domaine vers sa représentation publique."""
        return cls(
            peer_id=thread.peer_id,
            peer_name=thread.peer_name,
            peer_role=thread.peer_role,
            last_position=thread.last_position,
            unread=thread.unread,
        )


class MarkReadRequest(BaseModel):
    """Rang du dernier message lu dans un échange privé."""

    model_config = ConfigDict(extra="forbid")

    position: int = Field(ge=1, le=POSITION_MAX)


class PinsResponse(BaseModel):
    """Messages épinglés : ceux du MJ pour tous, puis ceux du lecteur pour lui seul."""

    shared: list[MessageResponse]
    mine: list[MessageResponse]


class GifResponse(BaseModel):
    """GIF proposé par la recherche.

    Attributs:
        url: adresse du GIF à envoyer dans le message.
        preview: adresse d'un aperçu plus léger, pour la grille de choix.
    """

    id: str
    title: str
    url: str
    preview: str
    width: int
    height: int

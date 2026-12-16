"""Routes du chat général.

Toute route exige une session. Les droits sur un message (auteur ou MJ) sont
contrôlés par le service.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import ContainerDep, CurrentAccount, enforce_rate_limit
from app.domain.chat import Channel
from app.schemas.chat import (
    EditMessageRequest,
    GifResponse,
    HistoryResponse,
    MarkReadRequest,
    MessageResponse,
    PinsResponse,
    PrivateThreadResponse,
    SendMessageRequest,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])

_HISTORY_PAGE_DEFAULT = 50
_HISTORY_PAGE_MAX = 100
_WRITE_WINDOW_SECONDS = 10.0
_WRITE_LIMIT_PER_ACCOUNT = 10
_GIF_QUERY_MAX = 50
_GIF_WINDOW_SECONDS = 60.0
_GIF_LIMIT_PER_ACCOUNT = 30


def _limit_writes(container: ContainerDep, account_id: UUID) -> None:
    """Limite le débit d'envoi, de modification et de suppression par compte."""
    enforce_rate_limit(
        container.rate_limiter,
        f"chat:account:{account_id}",
        _WRITE_LIMIT_PER_ACCOUNT,
        _WRITE_WINDOW_SECONDS,
    )


@router.get("/messages")
async def history(
    container: ContainerDep,
    account: CurrentAccount,
    channel: Channel = Channel.TABLE,
    peer: UUID | None = None,
    before: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=_HISTORY_PAGE_MAX)] = _HISTORY_PAGE_DEFAULT,
) -> HistoryResponse:
    """Retourne une page d'historique d'une rubrique, les plus récents par défaut.

    Un échange privé se lit avec ``peer``, l'autre participant.
    """
    messages, has_more = await container.chat_service.history(account, channel, before, limit, peer)
    return HistoryResponse(
        messages=[MessageResponse.from_message(message) for message in messages],
        has_more=has_more,
    )


@router.post("/messages", status_code=status.HTTP_201_CREATED)
async def send_message(
    payload: SendMessageRequest, container: ContainerDep, account: CurrentAccount
) -> MessageResponse:
    """Envoie un message à la table, en privé, ou dans la rubrique du MJ s'il en est l'auteur."""
    _limit_writes(container, account.id)
    message = await container.chat_service.send(
        account, payload.client_token, payload.body, payload.channel, payload.recipient_id
    )
    return MessageResponse.from_message(message)


@router.patch("/messages/{message_id}")
async def edit_message(
    message_id: UUID, payload: EditMessageRequest, container: ContainerDep, account: CurrentAccount
) -> MessageResponse:
    """Modifie un message : le sien, ou n'importe lequel pour le MJ."""
    _limit_writes(container, account.id)
    message = await container.chat_service.edit(account, message_id, payload.body)
    return MessageResponse.from_message(message)


@router.delete("/messages/{message_id}")
async def delete_message(
    message_id: UUID, container: ContainerDep, account: CurrentAccount
) -> MessageResponse:
    """Supprime un message en laissant sa trace."""
    _limit_writes(container, account.id)
    message = await container.chat_service.delete(account, message_id)
    return MessageResponse.from_message(message)


@router.get("/private")
async def private_threads(
    container: ContainerDep, account: CurrentAccount
) -> list[PrivateThreadResponse]:
    """Retourne les échanges privés du lecteur, du plus récent au plus ancien."""
    threads = await container.private_thread_service.list_for(account)
    return [PrivateThreadResponse.from_thread(thread) for thread in threads]


@router.put("/private/{peer_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_private_read(
    peer_id: UUID, payload: MarkReadRequest, container: ContainerDep, account: CurrentAccount
) -> None:
    """Marque comme lu l'échange avec ``peer_id``, pour le lecteur seul."""
    await container.private_thread_service.mark_read(account, peer_id, payload.position)


@router.get("/pins")
async def pins(container: ContainerDep, account: CurrentAccount) -> PinsResponse:
    """Retourne les épingles du MJ, communes à tous, et celles du lecteur."""
    shared, mine = await container.chat_service.pins(account)
    return PinsResponse(
        shared=[MessageResponse.from_message(message) for message in shared],
        mine=[MessageResponse.from_message(message) for message in mine],
    )


@router.put("/messages/{message_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
async def pin_message(message_id: UUID, container: ContainerDep, account: CurrentAccount) -> None:
    """Épingle un message : pour toute la table si c'est le MJ, sinon pour soi."""
    _limit_writes(container, account.id)
    await container.chat_service.pin(account, message_id, pinned=True)


@router.delete("/messages/{message_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
async def unpin_message(message_id: UUID, container: ContainerDep, account: CurrentAccount) -> None:
    """Retire une épingle, avec la même portée que pour la poser."""
    _limit_writes(container, account.id)
    await container.chat_service.pin(account, message_id, pinned=False)


@router.get("/gifs")
async def search_gifs(
    container: ContainerDep,
    account: CurrentAccount,
    q: Annotated[str, Query(max_length=_GIF_QUERY_MAX)] = "",
) -> list[GifResponse]:
    """Cherche des GIF à envoyer ; sans texte, les GIF du moment."""
    enforce_rate_limit(
        container.rate_limiter,
        f"chat:gifs:{account.id}",
        _GIF_LIMIT_PER_ACCOUNT,
        _GIF_WINDOW_SECONDS,
    )
    gifs = await container.gif_search.search(q)
    return [
        GifResponse(
            id=gif.id,
            title=gif.title,
            url=gif.url,
            preview=gif.preview,
            width=gif.width,
            height=gif.height,
        )
        for gif in gifs
    ]

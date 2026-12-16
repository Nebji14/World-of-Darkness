"""Enregistrement d'une partie : les extraits de parole deviennent du texte.

Chaque navigateur envoie la voix de son propre joueur : l'orateur est connu par
son compte. Le son n'est jamais gardé, seules les phrases le sont.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from app.core.errors import AppError, ErrorCode
from app.domain.accounts import Account
from app.domain.games import Game
from app.domain.speech import (
    LATE_CLIP_DELAY,
    ClipPiece,
    Segment,
    SpokenLine,
    is_wave,
    spoken_lines,
)
from app.gateways.groq import (
    ClipRefusedError,
    TranscriptionBusyError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
)


class GameDirectory(Protocol):
    """Accès aux parties attendu par le service."""

    async def get(self, game_id: UUID) -> Game | None: ...


class SpeechStore(Protocol):
    """Accès aux paroles attendu par le service."""

    async def add(
        self, game_id: UUID, account_id: UUID, clip_id: UUID, lines: list[SpokenLine]
    ) -> None: ...


class Transcriber(Protocol):
    """Service de transcription."""

    async def transcribe(self, audio: bytes, hint: str) -> list[Segment]: ...


class CastDirectory(Protocol):
    """Personnages joués à la table."""

    async def character_names(self) -> list[str]: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


class RecordingService:
    """Transcrit les extraits reçus et les rattache à la partie.

    Args:
        games: accès aux parties.
        speech: accès aux paroles enregistrées.
        transcriber: service de transcription.
        cast: noms des personnages, pour leur orthographe.
        now: horloge, remplacée par les tests.
    """

    def __init__(
        self,
        games: GameDirectory,
        speech: SpeechStore,
        transcriber: Transcriber,
        cast: CastDirectory,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._games = games
        self._speech = speech
        self._transcriber = transcriber
        self._cast = cast
        self._now = now

    async def add_clip(
        self,
        speaker: Account,
        game_id: UUID,
        clip_id: UUID,
        pieces: list[ClipPiece],
        audio: bytes,
    ) -> None:
        """Transcrit un extrait et enregistre ses phrases.

        Args:
            clip_id: numéro choisi par le navigateur ; un renvoi garde le même.

        Raises:
            AppError: ``not_found`` pour une partie inconnue, ``recording_closed``
                longtemps après sa fin, ``validation_error`` pour un son illisible,
                ``rate_limited`` ou ``service_unavailable`` s'il faut renvoyer
                l'extrait plus tard, ``transcription_not_configured`` sans clé valide.
        """
        received_at = self._now()
        game = await self._games.get(game_id)
        if game is None:
            raise AppError(ErrorCode.NOT_FOUND, "Partie introuvable.", status_code=404)
        if game.ended_at is not None and received_at - game.ended_at > LATE_CLIP_DELAY:
            raise AppError(ErrorCode.RECORDING_CLOSED, "Partie terminée.", status_code=409)
        if not is_wave(audio):
            raise _unreadable()
        segments = await self._transcribe(audio)
        lines = spoken_lines(segments, pieces, received_at, game)
        if lines:
            await self._speech.add(game.id, speaker.id, clip_id, lines)

    async def _transcribe(self, audio: bytes) -> list[Segment]:
        names = ", ".join(await self._cast.character_names())
        hint = f"Partie de jeu de rôle Hunter. Personnages : {names}." if names else ""
        try:
            return await self._transcriber.transcribe(audio, hint)
        except TranscriptionNotConfiguredError:
            raise AppError(
                ErrorCode.TRANSCRIPTION_NOT_CONFIGURED,
                "Transcription non configurée.",
                status_code=503,
            ) from None
        except TranscriptionBusyError:
            raise AppError(
                ErrorCode.RATE_LIMITED, "Transcription saturée.", status_code=429
            ) from None
        except ClipRefusedError:
            raise _unreadable() from None
        except TranscriptionError:
            raise AppError(
                ErrorCode.SERVICE_UNAVAILABLE, "Service indisponible.", status_code=503
            ) from None


def _unreadable() -> AppError:
    return AppError(ErrorCode.VALIDATION_ERROR, "Extrait illisible.", status_code=422)

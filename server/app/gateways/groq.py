"""Client de l'API Groq : transcription de la parole.

Les erreurs ne journalisent ni la clé, ni le son, ni le texte reconnu.
"""

import logging
from datetime import timedelta
from typing import Any

import httpx

from app.core.config import Settings
from app.domain.speech import Segment

logger = logging.getLogger(__name__)

_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
_MODEL = "whisper-large-v3-turbo"
_LANGUAGE = "fr"
_TIMEOUT_SECONDS = 30.0


class TranscriptionError(Exception):
    """Le service est injoignable ou en panne : l'extrait peut être renvoyé."""


class TranscriptionNotConfiguredError(TranscriptionError):
    """La clé d'accès est absente ou refusée."""


class TranscriptionBusyError(TranscriptionError):
    """La limite de l'offre gratuite est atteinte pour le moment."""


class ClipRefusedError(TranscriptionError):
    """L'extrait est illisible : le renvoyer ne servirait à rien."""


class GroqGateway:
    """Transcription de courts extraits.

    Args:
        settings: configuration du serveur (clé d'accès).
        client: client HTTP partagé, fermé par l'application à l'arrêt.
    """

    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self._key = settings.groq_api_key.get_secret_value()
        self._client = client

    async def transcribe(self, audio: bytes, hint: str) -> list[Segment]:
        """Reconnaît les phrases d'un extrait WAVE.

        Args:
            hint: contexte donné au modèle, pour l'orthographe des noms propres.

        Raises:
            TranscriptionError: si la transcription échoue ; la classe précise la cause.
        """
        if not self._key:
            raise TranscriptionNotConfiguredError
        try:
            response = await self._client.post(
                _URL,
                headers={"Authorization": f"Bearer {self._key}"},
                files={"file": ("extrait.wav", audio, "audio/wav")},
                data={
                    "model": _MODEL,
                    "language": _LANGUAGE,
                    "prompt": hint,
                    "response_format": "verbose_json",
                    "temperature": "0",
                },
                timeout=_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            logger.error("Transcription injoignable", extra={"error": type(exc).__name__})
            raise TranscriptionError from None
        if not response.is_success:
            raise _failure(response.status_code)
        try:
            return [_segment(item) for item in response.json()["segments"]]
        except (KeyError, TypeError, ValueError):
            logger.error("Réponse de transcription illisible")
            raise TranscriptionError from None


def _failure(status: int) -> TranscriptionError:
    if status == 429:
        logger.warning("Limite de transcription atteinte")
        return TranscriptionBusyError()
    logger.error("Transcription refusée", extra={"status": status})
    if status in (401, 403):
        return TranscriptionNotConfiguredError()
    return ClipRefusedError() if status in (400, 413, 422) else TranscriptionError()


def _segment(item: dict[str, Any]) -> Segment:
    return Segment(
        start=timedelta(seconds=float(item["start"])),
        text=str(item["text"]),
        silence=float(item.get("no_speech_prob", 0.0)),
        confidence=float(item.get("avg_logprob", 0.0)),
    )

"""Client de l'API Gemini : transcription de la parole.

Les erreurs ne journalisent ni la clé, ni le son, ni le texte reconnu.
"""

import base64
import logging
from datetime import timedelta
from typing import Any

import httpx

from app.core.config import Settings
from app.domain.speech import Segment, Word, sentences
from app.gateways.transcription import (
    ClipRefusedError,
    TranscriptionBusyError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
)

logger = logging.getLogger(__name__)

_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-transcribe-1:generateContent"
_LANGUAGE = "fr-FR"
_TIMEOUT_SECONDS = 45.0
_MAX_VOCABULARY = 1000


class GeminiSpeechGateway:
    """Transcription d'extraits, chaque mot étant daté.

    Args:
        settings: configuration du serveur (clé d'accès).
        client: client HTTP partagé, fermé par l'application à l'arrêt.
    """

    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self._key = settings.gemini_api_key.get_secret_value()
        self._client = client

    async def transcribe(self, audio: bytes, names: list[str]) -> list[Segment]:
        """Reconnaît les phrases d'un extrait WAVE ; aucune pour un silence.

        Args:
            names: noms propres attendus, pour leur orthographe.

        Raises:
            TranscriptionError: si la transcription échoue ; la classe précise la cause.
        """
        if not self._key:
            raise TranscriptionNotConfiguredError
        options: dict[str, Any] = {"languageCodes": [_LANGUAGE], "wordTimestamp": True}
        if names:
            options["customVocabulary"] = _vocabulary(names)
        sound = {"mimeType": "audio/wav", "data": base64.b64encode(audio).decode()}
        try:
            response = await self._client.post(
                _URL,
                headers={"x-goog-api-key": self._key},
                json={
                    "contents": [{"role": "user", "parts": [{"inlineData": sound}]}],
                    "generationConfig": {"audioTranscriptionConfig": options},
                },
                timeout=_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            logger.error("Transcription Gemini injoignable", extra={"error": type(exc).__name__})
            raise TranscriptionError from None
        if not response.is_success:
            raise _failure(response)
        try:
            candidate = response.json()["candidates"][0]
            if candidate.get("finishReason") != "STOP":
                raise ValueError
            parts = candidate.get("content", {}).get("parts", [])
            return sentences([_word(w) for p in parts for w in _words(p)])
        except (KeyError, IndexError, TypeError, AttributeError, ValueError):
            logger.error("Réponse de transcription Gemini illisible")
            raise TranscriptionError from None


def _vocabulary(names: list[str]) -> list[str]:
    """Ajoute chaque prénom et chaque nom seuls : à la table, on dit rarement les deux."""
    parts = [part for name in names for part in (name, *name.split()) if len(part) > 2]
    return list(dict.fromkeys(parts))[:_MAX_VOCABULARY]


def _failure(response: httpx.Response) -> TranscriptionError:
    status = response.status_code
    if status == 429:
        logger.warning("Limite de transcription Gemini atteinte")
        return TranscriptionBusyError()
    logger.error("Transcription Gemini refusée", extra={"status": status})
    # Une clé invalide répond 400, avec ce motif.
    if status in (401, 403) or "API_KEY_INVALID" in response.text:
        return TranscriptionNotConfiguredError()
    return ClipRefusedError() if status in (400, 413) else TranscriptionError()


def _words(part: dict[str, Any]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = part["audioTranscription"]["words"]
    return words


def _word(item: dict[str, Any]) -> Word:
    # Un décalage nul peut être omis de la réponse.
    start = str(item.get("startOffset", "0s")).removesuffix("s")
    return Word(timedelta(seconds=float(start)), str(item["word"]))

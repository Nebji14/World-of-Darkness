"""Client de l'API Gemini : récit d'une partie, extrait par extrait.

Les erreurs ne journalisent ni la clé, ni les paroles, ni le résumé.
"""

import json
import logging
from typing import Any

import httpx

from app.core.config import Settings
from app.domain.reports import MAX_BODY_LENGTH, MAX_TITLE_LENGTH, WrittenReport, split_transcript
from app.gateways.report_prompt import (
    CAST_INSTRUCTIONS,
    CAST_SCHEMA,
    STORY_INSTRUCTIONS,
    STORY_SCHEMA,
    TITLE_INSTRUCTIONS,
    TITLE_SCHEMA,
    story_request,
)

logger = logging.getLogger(__name__)

_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# Le plus rapide d'abord : il répond en quelques secondes, quand les modèles plus
# récents, souvent saturés, font attendre plusieurs minutes. Chacun a sa propre limite.
_MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash")
_TIMEOUT_SECONDS = 120.0
# Le raisonnement du modèle est compté dans cette limite.
_MAX_OUTPUT_TOKENS = 32_768
# Le récit entier doit tenir dans la longueur enregistrable.
_MAX_STORY_WORDS = 5_500
_MAX_PART_WORDS = 1_100
_MIN_PART_WORDS = 120
# Signes transcrits pour un mot de récit : une partie très courte donne un récit court.
_TRANSCRIPT_LENGTH_PER_WORD = 36
_NO_STORY = WrittenReport("Partie sans histoire", "L'histoire n'a pas commencé.")


class WritingError(Exception):
    """Le service est injoignable, en panne, ou sa réponse est inutilisable."""


class WritingNotConfiguredError(WritingError):
    """La clé d'accès est absente ou refusée."""


class WritingBusyError(WritingError):
    """La limite d'utilisation est atteinte pour le moment."""


class GeminiGateway:
    """Rédaction de résumés.

    Args:
        settings: configuration du serveur (clé d'accès).
        client: client HTTP partagé, fermé par l'application à l'arrêt.
    """

    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self._key = settings.gemini_api_key.get_secret_value()
        self._client = client

    async def write(self, transcript: str) -> WrittenReport:
        """Raconte une partie d'après sa transcription, extrait après extrait.

        Raises:
            WritingError: si un extrait n'aboutit avec aucun modèle ; la classe
                précise la cause.
        """
        if not self._key:
            raise WritingNotConfiguredError
        # Relevés sur toute la soirée : un extrait seul ne permet pas de corriger un nom déformé.
        cast = await self._ask(CAST_INSTRUCTIONS, CAST_SCHEMA, transcript)
        names = json.dumps(cast.get("names") or [], ensure_ascii=False)
        parts = split_transcript(transcript)
        story = ""
        for number, part in enumerate(parts, start=1):
            words = _words(part, len(parts))
            request = story_request(part, number, len(parts), words, story, names)
            answer = await self._ask(STORY_INSTRUCTIONS, STORY_SCHEMA, request)
            story = "\n\n".join(filter(None, [story, *_paragraphs(answer)]))
        if not story:
            return _NO_STORY
        heading = await self._ask(TITLE_INSTRUCTIONS, TITLE_SCHEMA, story)
        title, brief = _text(heading, "title"), " ".join(_text(heading, "brief").split())
        if not title:
            logger.error("Résumé sans titre")
            raise WritingError
        if brief:
            # En tête du texte, le MJ le corrige et le retrouve dans le PDF comme le reste.
            story = f"## En bref\n\n{brief}\n\n{story}"
        return WrittenReport(title[:MAX_TITLE_LENGTH], story[:MAX_BODY_LENGTH])

    async def _ask(self, instructions: str, schema: dict[str, Any], text: str) -> dict[str, Any]:
        """Interroge les modèles l'un après l'autre, jusqu'à une réponse."""
        failure = WritingError()
        for model in _MODELS:
            try:
                return await self._ask_model(model, instructions, schema, text)
            except WritingNotConfiguredError:
                raise
            except WritingError as exc:
                failure = exc
        raise failure

    async def _ask_model(
        self, model: str, instructions: str, schema: dict[str, Any], text: str
    ) -> dict[str, Any]:
        try:
            response = await self._client.post(
                _URL.format(model=model),
                headers={"x-goog-api-key": self._key},
                json={
                    "systemInstruction": {"parts": [{"text": instructions}]},
                    "contents": [{"role": "user", "parts": [{"text": text}]}],
                    "generationConfig": {
                        "maxOutputTokens": _MAX_OUTPUT_TOKENS,
                        "responseFormat": {
                            "text": {"mimeType": "APPLICATION_JSON", "schema": schema}
                        },
                    },
                },
                timeout=_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            logger.warning(
                "Modèle de résumé injoignable", extra={"model": model, "error": type(exc).__name__}
            )
            raise WritingError from None
        if not response.is_success:
            raise _failure(response)
        return _read(response)


def _failure(response: httpx.Response) -> WritingError:
    status = response.status_code
    if status == 429:
        logger.warning("Limite de résumés atteinte")
        return WritingBusyError()
    logger.error("Résumé refusé", extra={"status": status})
    # Une clé invalide répond 400, avec ce motif.
    if status in (401, 403) or "API_KEY_INVALID" in response.text:
        return WritingNotConfiguredError()
    return WritingError()


def _read(response: httpx.Response) -> dict[str, Any]:
    try:
        candidate = response.json()["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise ValueError
        parts = candidate["content"]["parts"]
        answer = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        if not isinstance(answer, dict):
            raise TypeError
    except (KeyError, IndexError, TypeError, AttributeError, ValueError):
        logger.error("Résumé illisible ou interrompu")
        raise WritingError from None
    return answer


def _text(answer: dict[str, Any], field: str) -> str:
    return str(answer.get(field) or "").strip()


def _paragraphs(answer: dict[str, Any]) -> list[str]:
    found = answer.get("paragraphs")
    if not isinstance(found, list):
        logger.error("Récit illisible")
        raise WritingError
    return [text for text in (str(item).strip() for item in found) if text]


def _words(part: str, total: int) -> int:
    """Longueur demandée pour un extrait : selon ce qui s'y dit, dans la limite du récit."""
    most = min(_MAX_PART_WORDS, _MAX_STORY_WORDS // total)
    return max(_MIN_PART_WORDS, min(most, len(part) // _TRANSCRIPT_LENGTH_PER_WORD))

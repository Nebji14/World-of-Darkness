"""Client de l'API Gemini : rédaction du résumé d'une partie.

Les erreurs ne journalisent ni la clé, ni les paroles, ni le résumé.
"""

import json
import logging

import httpx

from app.core.config import Settings
from app.domain.reports import MAX_BODY_LENGTH, MAX_TITLE_LENGTH, WrittenReport
from app.gateways.report_prompt import INSTRUCTIONS, SCHEMA

logger = logging.getLogger(__name__)

_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# Le plus rapide d'abord : il répond en quelques secondes, quand les modèles plus
# récents, souvent saturés, font attendre plusieurs minutes. Chacun a sa propre limite.
_MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash")
_TIMEOUT_SECONDS = 120.0
# Le raisonnement du modèle est compté dans cette limite.
_MAX_OUTPUT_TOKENS = 32_768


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
        """Résume la transcription d'une partie, avec le premier modèle qui répond.

        Raises:
            WritingError: si aucun modèle n'aboutit ; la classe précise la cause.
        """
        if not self._key:
            raise WritingNotConfiguredError
        failure = WritingError()
        for model in _MODELS:
            try:
                return await self._write_with(model, transcript)
            except WritingNotConfiguredError:
                raise
            except WritingError as exc:
                failure = exc
        raise failure

    async def _write_with(self, model: str, transcript: str) -> WrittenReport:
        try:
            response = await self._client.post(
                _URL.format(model=model),
                headers={"x-goog-api-key": self._key},
                json={
                    "systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
                    "contents": [{"role": "user", "parts": [{"text": transcript}]}],
                    "generationConfig": {
                        "maxOutputTokens": _MAX_OUTPUT_TOKENS,
                        "responseFormat": {
                            "text": {"mimeType": "APPLICATION_JSON", "schema": SCHEMA}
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


def _read(response: httpx.Response) -> WrittenReport:
    try:
        candidate = response.json()["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise ValueError
        parts = candidate["content"]["parts"]
        answer = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
        title, body = str(answer["title"]).strip(), str(answer["body"]).strip()
        brief = " ".join(str(answer.get("brief") or "").split())
    except (KeyError, IndexError, TypeError, AttributeError, ValueError):
        logger.error("Résumé illisible ou interrompu")
        raise WritingError from None
    if not title or not body:
        logger.error("Résumé vide")
        raise WritingError
    if brief:
        # En tête du texte, le MJ le corrige et le retrouve dans le PDF comme le reste.
        body = f"## En bref\n\n{brief}\n\n{body}"
    return WrittenReport(title[:MAX_TITLE_LENGTH], body[:MAX_BODY_LENGTH])

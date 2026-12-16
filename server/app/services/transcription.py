"""Choix du service de transcription : le premier qui répond."""

from collections.abc import Sequence
from typing import Protocol

from app.domain.speech import Segment
from app.gateways.transcription import TranscriptionError, TranscriptionNotConfiguredError


class Transcriber(Protocol):
    """Service de transcription."""

    async def transcribe(self, audio: bytes, names: list[str]) -> list[Segment]: ...


class RelayTranscriber:
    """Essaie plusieurs services dans l'ordre.

    Un refus de l'extrait est vérifié auprès du suivant : sa cause peut être
    propre au premier service.

    Args:
        services: du service principal au dernier secours.
    """

    def __init__(self, services: Sequence[Transcriber]) -> None:
        self._services = tuple(services)

    async def transcribe(self, audio: bytes, names: list[str]) -> list[Segment]:
        """Reconnaît les phrases d'un extrait.

        Raises:
            TranscriptionError: si aucun service n'aboutit. L'échec du service
                principal l'emporte, sauf s'il n'est pas configuré.
        """
        failure: TranscriptionError = TranscriptionNotConfiguredError()
        for service in self._services:
            try:
                return await service.transcribe(audio, names)
            except TranscriptionError as exc:
                if isinstance(failure, TranscriptionNotConfiguredError):
                    failure = exc
        raise failure

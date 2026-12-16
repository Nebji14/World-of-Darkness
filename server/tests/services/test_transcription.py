"""Relais entre services de transcription."""

import asyncio

import pytest

from app.gateways.transcription import (
    TranscriptionBusyError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
)
from app.services.transcription import RelayTranscriber
from tests.fake_games import FakeTranscriber


def _services(*failures: Exception | None) -> list[FakeTranscriber]:
    services = [FakeTranscriber() for _ in failures]
    for service, failure in zip(services, failures, strict=True):
        service.failure = failure
    return services


def _run(services: list[FakeTranscriber]) -> str:
    (segment,) = asyncio.run(RelayTranscriber(services).transcribe(b"RIFF", ["Isaac"]))
    return segment.text


def test_the_backup_is_left_alone_when_the_main_service_answers() -> None:
    main, backup = services = _services(None, None)

    assert _run(services)
    assert (len(main.names), len(backup.names)) == (1, 0)


def test_the_backup_takes_over() -> None:
    main, backup = services = _services(TranscriptionBusyError(), None)

    assert _run(services)
    assert main.names == backup.names == [["Isaac"]]


@pytest.mark.parametrize(
    ("failures", "expected"),
    [
        # Le service principal reviendra : l'extrait doit être renvoyé plus tard.
        ((TranscriptionBusyError(), TranscriptionNotConfiguredError()), TranscriptionBusyError),
        ((TranscriptionNotConfiguredError(), TranscriptionError()), TranscriptionError),
        (
            (TranscriptionNotConfiguredError(), TranscriptionNotConfiguredError()),
            TranscriptionNotConfiguredError,
        ),
    ],
)
def test_failure_of_every_service(failures: tuple[Exception, ...], expected: type) -> None:
    with pytest.raises(TranscriptionError) as raised:
        _run(_services(*failures))
    assert raised.type is expected

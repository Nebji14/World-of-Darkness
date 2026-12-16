"""Échecs communs aux services de transcription."""


class TranscriptionError(Exception):
    """Le service est injoignable ou en panne : l'extrait peut être renvoyé."""


class TranscriptionNotConfiguredError(TranscriptionError):
    """La clé d'accès est absente ou refusée."""


class TranscriptionBusyError(TranscriptionError):
    """La limite de l'offre gratuite est atteinte pour le moment."""


class ClipRefusedError(TranscriptionError):
    """L'extrait est illisible : le renvoyer ne servirait à rien."""

"""Règles des parties : période de jeu et présence des joueurs.

Module pur : aucun accès réseau ni base de données.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

# Une page rechargée ou une session renouvelée coupe la connexion quelques
# secondes : ce n'est pas un départ de la partie.
BRIEF_ABSENCE = timedelta(minutes=2)


@dataclass(frozen=True, slots=True)
class Game:
    """Partie de la campagne ; en cours tant que ``ended_at`` vaut ``None``.

    Attributs:
        recording_paused_at: début de la pause de l'enregistrement, ``None``
            quand il tourne.
    """

    id: UUID
    started_at: datetime
    ended_at: datetime | None = None
    recording_paused_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Attendance:
    """Passage d'un joueur pendant une partie.

    Attributs:
        account_id: ``None`` si le compte a été supprimé.
        left_at: ``None`` tant que le joueur est là.
    """

    id: UUID
    account_id: UUID | None
    arrived_at: datetime
    left_at: datetime | None


@dataclass(frozen=True, slots=True)
class AttendanceChanges:
    """Écritures à faire pour que la présence enregistrée suive la table.

    Attributs:
        arrived: joueurs dont un passage commence.
        resumed: passages à rouvrir, après une brève absence.
        left: passages à terminer.
    """

    arrived: set[UUID]
    resumed: set[UUID]
    left: set[UUID]

    def __bool__(self) -> bool:
        return bool(self.arrived or self.resumed or self.left)


def attendance_changes(
    latest: list[Attendance], online: set[UUID], now: datetime
) -> AttendanceChanges:
    """Compare les joueurs connectés à la présence enregistrée.

    Args:
        latest: dernier passage de chaque joueur dans la partie en cours.
        online: joueurs connectés à la table.
    """
    changes = AttendanceChanges(arrived=set(online), resumed=set(), left=set())
    for passage in latest:
        present = passage.account_id in online
        if passage.left_at is None:
            if not present:
                changes.left.add(passage.id)
        elif present and now - passage.left_at <= BRIEF_ABSENCE:
            changes.resumed.add(passage.id)
        else:
            continue
        if present and passage.account_id is not None:
            changes.arrived.discard(passage.account_id)
    return changes

"""Encart d'initiative de la table.

L'encart s'ouvre pour toute la table dès le premier jet d'initiative, et la
liste se range au fil des suivants. Le meilleur score commence ; le MJ fait
passer la main d'un personnage à l'autre, et ferme l'encart à la fin du combat.
L'état vit en mémoire du serveur : un redémarrage le vide, comme la musique.
"""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.core.errors import AppError, ErrorCode
from app.domain.accounts import Account, Role
from app.domain.dice import RollKind
from app.domain.dice_roll import DiceRoll
from app.domain.initiative import InitiativeEntry, following, ranked, record


class InitiativeBroadcaster(Protocol):
    """Signale un changement de l'encart ; chacun le relit."""

    async def initiative_changed(self) -> None: ...


@dataclass(frozen=True, slots=True)
class InitiativeView:
    """Encart commun à toute la table, vide hors combat.

    Attributs:
        active_id: personnage dont c'est le tour ; ``None`` sans aucun jet.
    """

    entries: list[InitiativeEntry]
    active_id: UUID | None


class InitiativeService:
    """Tient la liste des jets d'initiative et le tour en cours.

    Args:
        broadcaster: diffusion du changement à la table.
    """

    def __init__(self, broadcaster: InitiativeBroadcaster) -> None:
        self._broadcaster = broadcaster
        self._entries: list[InitiativeEntry] = []
        # Tant que le MJ n'a pas passé la main, elle suit le meilleur score.
        self._active: UUID | None = None
        self._arrivals = 0

    def view(self) -> InitiativeView:
        """Retourne l'ordre du tour et le personnage qui a la main."""
        order = ranked(self._entries)
        return InitiativeView(order, self._active or following(order, None))

    async def roll_finished(self, roll: DiceRoll) -> None:
        """Retient un jet d'initiative terminé ; les autres jets sont ignorés."""
        if roll.kind is not RollKind.INITIATIVE or roll.character_id is None or roll.total is None:
            return
        self._arrivals += 1
        entry = InitiativeEntry(
            character_id=roll.character_id,
            name=roll.roller_name,
            total=roll.total,
            is_npc=roll.roller_role is Role.GM,
            portrait=None if roll.secret else roll.portrait,
            order=self._arrivals,
        )
        self._entries = record(self._entries, entry)
        await self._broadcaster.initiative_changed()

    async def advance(self, actor: Account) -> None:
        """Passe la main au personnage suivant, puis revient au premier après le dernier.

        Raises:
            AppError: ``forbidden`` pour un joueur.
        """
        _require_gm(actor)
        current = self.view()
        self._active = following(current.entries, current.active_id)
        await self._broadcaster.initiative_changed()

    async def select(self, actor: Account, character_id: UUID) -> None:
        """Donne la main à un personnage précis de la liste.

        Raises:
            AppError: ``forbidden`` pour un joueur, ``not_found`` hors de la liste.
        """
        _require_gm(actor)
        if all(entry.character_id != character_id for entry in self._entries):
            raise AppError(
                ErrorCode.NOT_FOUND, "Personnage absent de l'initiative.", status_code=404
            )
        self._active = character_id
        await self._broadcaster.initiative_changed()

    async def close(self, actor: Account) -> None:
        """Ferme l'encart et oublie les jets : le prochain combat repart de zéro.

        Raises:
            AppError: ``forbidden`` pour un joueur.
        """
        _require_gm(actor)
        self._entries = []
        self._active = None
        await self._broadcaster.initiative_changed()


def _require_gm(actor: Account) -> None:
    if actor.role is not Role.GM:
        raise AppError(ErrorCode.FORBIDDEN, "Réservé au MJ.", status_code=403)

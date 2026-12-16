/** Appels API de l'encart d'initiative. */
import { ApiError, apiRequest, isRecord } from "@/shared/api/client";

export interface InitiativeEntry {
  readonly characterId: string;
  readonly name: string;
  readonly total: number;
  readonly isNpc: boolean;
  /** Image de la forme qui a lancé ; `null` sans image visible. */
  readonly portrait: string | null;
}

export interface InitiativeBoard {
  /** Dans l'ordre du tour ; vide hors combat. */
  readonly entries: readonly InitiativeEntry[];
  /** Personnage dont c'est le tour ; `null` sans aucun jet. */
  readonly activeId: string | null;
}

function parseEntry(data: unknown): InitiativeEntry {
  if (
    !isRecord(data) ||
    typeof data.character_id !== "string" ||
    typeof data.name !== "string" ||
    typeof data.total !== "number" ||
    typeof data.is_npc !== "boolean" ||
    (data.portrait !== null && typeof data.portrait !== "string")
  ) {
    throw new ApiError(502, "internal_error");
  }
  return {
    characterId: data.character_id,
    name: data.name,
    total: data.total,
    isNpc: data.is_npc,
    portrait: data.portrait,
  };
}

function parseBoard(data: unknown): InitiativeBoard {
  if (
    !isRecord(data) ||
    !Array.isArray(data.entries) ||
    (data.active_id !== null && typeof data.active_id !== "string")
  ) {
    throw new ApiError(502, "internal_error");
  }
  return { entries: data.entries.map(parseEntry), activeId: data.active_id };
}

export function fetchInitiative(): Promise<InitiativeBoard> {
  return apiRequest("/api/initiative", { parse: parseBoard });
}

/** Le MJ passe la main au personnage suivant, puis revient au premier. */
export function nextInitiativeTurn(): Promise<void> {
  return apiRequest("/api/initiative/next", { method: "POST" });
}

/** Le MJ donne la main à un personnage de la liste. */
export function selectInitiativeTurn(characterId: string): Promise<void> {
  return apiRequest("/api/initiative/active", {
    method: "PUT",
    body: { character_id: characterId },
  });
}

/** Le MJ ferme l'encart et efface les jets. */
export function closeInitiative(): Promise<void> {
  return apiRequest("/api/initiative", { method: "DELETE" });
}

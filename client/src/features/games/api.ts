/** Appels API des parties. */
import { ApiError, apiRequest, isRecord } from "@/shared/api/client";

export interface CurrentGame {
  readonly id: string;
  readonly startedAt: Date;
  /** Le MJ a suspendu l'enregistrement ; la partie continue. */
  readonly recordingPaused: boolean;
}

/** Lit la partie en cours ; `null` entre deux parties. */
export function parseCurrentGame(data: unknown): CurrentGame | null {
  if (isRecord(data) && data.game === null) {
    return null;
  }
  const game = isRecord(data) ? data.game : undefined;
  if (
    !isRecord(game) ||
    typeof game.id !== "string" ||
    typeof game.started_at !== "string" ||
    typeof game.recording_paused !== "boolean" ||
    Number.isNaN(Date.parse(game.started_at))
  ) {
    throw new ApiError(502, "internal_error");
  }
  return {
    id: game.id,
    startedAt: new Date(game.started_at),
    recordingPaused: game.recording_paused,
  };
}

export function fetchCurrentGame(): Promise<CurrentGame | null> {
  return apiRequest("/api/games/current", { parse: parseCurrentGame });
}

/** Le MJ démarre une partie. */
export function startGame(): Promise<void> {
  return apiRequest("/api/games/current", { method: "POST" });
}

/** Le MJ arrête la partie en cours, qui reste enregistrée. */
export function endGame(): Promise<void> {
  return apiRequest("/api/games/current", { method: "DELETE" });
}

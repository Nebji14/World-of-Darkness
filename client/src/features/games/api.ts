/** Appels API des parties. */
import { ApiError, apiRequest, isRecord } from "@/shared/api/client";

/** Début de la partie en cours ; `null` entre deux parties. */
export type GameStart = Date | null;

export function parseCurrentGame(data: unknown): GameStart {
  if (isRecord(data) && data.started_at === null) {
    return null;
  }
  const start =
    isRecord(data) && typeof data.started_at === "string" ? new Date(data.started_at) : null;
  if (start === null || Number.isNaN(start.getTime())) {
    throw new ApiError(502, "internal_error");
  }
  return start;
}

export function fetchCurrentGame(): Promise<GameStart> {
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

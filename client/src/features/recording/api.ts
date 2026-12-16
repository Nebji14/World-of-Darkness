/** Appels API de l'enregistrement d'une partie. */
import { apiRequest, uploadFile } from "@/shared/api/client";

import type { Clip } from "./speechClips";
import { encodeWave } from "./wave";

export interface ClipUpload {
  readonly id: string;
  readonly gameId: string;
  readonly clip: Clip;
}

/**
 * Envoie un extrait à transcrire.
 *
 * L'ancienneté de chaque prise de parole est recalculée à chaque essai : le
 * serveur date les paroles avec sa propre horloge.
 */
export function sendClip({ id, gameId, clip }: ClipUpload): Promise<void> {
  const now = Date.now();
  const query = new URLSearchParams(
    clip.pieces.map((piece) => ["piece", `${piece.offsetMs}:${Math.max(0, now - piece.spokenAt)}`]),
  );
  return uploadFile(
    `/api/games/${gameId}/clips/${id}?${query}`,
    encodeWave(clip.blocks),
    () => undefined,
    () => undefined,
  );
}

/** Le MJ suspend ou relance l'enregistrement pour toute la table. */
export function pauseRecording(paused: boolean): Promise<void> {
  return apiRequest("/api/games/current/recording", { method: "PUT", body: { paused } });
}

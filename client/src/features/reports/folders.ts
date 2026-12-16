/** Dossiers où le MJ range les parties : appels API et répartition. */
import { ApiError, apiRequest, isRecord } from "@/shared/api/client";

import type { PlayedGame } from "./api";

const PATH = "/api/game-folders";
export const FOLDER_NAME_MAX = 60;

export interface GameFolder {
  readonly id: string;
  readonly name: string;
}

/** Parties d'un dossier ; `folder` vaut `null` pour celles qui n'en ont pas. */
export interface GameGroup {
  readonly folder: GameFolder | null;
  readonly games: readonly PlayedGame[];
}

export function parseFolder(data: unknown): GameFolder {
  if (!isRecord(data) || typeof data.id !== "string" || typeof data.name !== "string") {
    throw new ApiError(502, "internal_error");
  }
  return { id: data.id, name: data.name };
}

export function fetchFolders(): Promise<readonly GameFolder[]> {
  return apiRequest(PATH, {
    parse: (data) => {
      if (!Array.isArray(data)) {
        throw new ApiError(502, "internal_error");
      }
      return data.map(parseFolder);
    },
  });
}

export function createFolder(name: string): Promise<void> {
  return apiRequest(PATH, { method: "POST", body: { name } });
}

export function renameFolder(folderId: string, name: string): Promise<void> {
  return apiRequest(`${PATH}/${folderId}`, { method: "PATCH", body: { name } });
}

/** Supprime un dossier ; ses parties restent dans l'historique. */
export function deleteFolder(folderId: string): Promise<void> {
  return apiRequest(`${PATH}/${folderId}`, { method: "DELETE" });
}

/** Range une partie dans un dossier, ou l'en sort avec `null`. */
export function fileGame(gameId: string, folderId: string | null): Promise<void> {
  return apiRequest(`/api/game-reports/${gameId}/folder`, {
    method: "PUT",
    body: { folder_id: folderId },
  });
}

/** Répartit les parties : d'abord celles à ranger, puis chaque dossier, même vide. */
export function groupGames(
  games: readonly PlayedGame[],
  folders: readonly GameFolder[],
): readonly GameGroup[] {
  const known = new Set(folders.map((folder) => folder.id));
  const loose = games.filter((game) => game.folderId === null || !known.has(game.folderId));
  const groups: GameGroup[] = folders.map((folder) => ({
    folder,
    games: games.filter((game) => game.folderId === folder.id),
  }));
  return loose.length === 0 ? groups : [{ folder: null, games: loose }, ...groups];
}

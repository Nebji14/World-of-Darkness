"use client";

/**
 * Partie en cours, tenue à jour : relue à l'ouverture, à chaque reconnexion et
 * à chaque signal du serveur.
 */
import { useCallback, useEffect, useState } from "react";

import type { RealtimeClient, RealtimeStatus } from "@/shared/realtime/client";

import { fetchCurrentGame, type CurrentGame } from "./api";

/** Retourne `undefined` tant que l'état n'est pas connu. */
export function useCurrentGame(
  realtime: RealtimeClient | null,
  status: RealtimeStatus,
): CurrentGame | null | undefined {
  const [game, setGame] = useState<CurrentGame | null | undefined>(undefined);

  const reload = useCallback(() => {
    fetchCurrentGame().then(setGame, (error: unknown) =>
      console.warn("Partie en cours non relue", error),
    );
  }, []);

  useEffect(() => {
    if (status === "online") {
      reload();
    }
  }, [status, reload]);

  useEffect(() => {
    if (realtime === null) {
      return;
    }
    return realtime.on("game.changed", reload);
  }, [realtime, reload]);

  return game;
}

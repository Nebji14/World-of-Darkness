"use client";

/**
 * Encart d'initiative tenu à jour : relu à l'ouverture, à chaque reconnexion
 * et à chaque signal du serveur, qui ne transmet aucune donnée par le temps réel.
 */
import { useCallback, useEffect, useState } from "react";

import type { RealtimeClient, RealtimeStatus } from "@/shared/realtime/client";

import { fetchInitiative, type InitiativeBoard } from "./api";

const EMPTY: InitiativeBoard = { entries: [], activeId: null };

export function useInitiative(
  realtime: RealtimeClient | null,
  status: RealtimeStatus,
): InitiativeBoard {
  const [board, setBoard] = useState<InitiativeBoard>(EMPTY);

  const reload = useCallback(() => {
    fetchInitiative().then(setBoard, (error: unknown) =>
      console.warn("Initiative non relue", error),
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
    return realtime.on("initiative.changed", reload);
  }, [realtime, reload]);

  return board;
}

"use client";

/**
 * État de l'historique des parties.
 *
 * - La liste et la partie choisie se rechargent à la fin d'une partie et à
 *   chaque changement d'un résumé, dont la rédaction se fait sur le serveur.
 * - La partie la plus récente est choisie à l'ouverture.
 * - Sans session, la fenêtre se ferme.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/shared/api/client";
import { useDetachedRealtime } from "@/shared/realtime/useDetachedRealtime";

import { fetchGameDetails, fetchPlayedGames, type GameDetails, type PlayedGame } from "./api";
import { fetchFolders, type GameFolder } from "./folders";

const REALTIME_EVENTS = ["reports.changed", "game.changed"] as const;

export interface ReportsToolState {
  /** `null` tant que la liste n'est pas chargée. */
  readonly games: readonly PlayedGame[] | null;
  readonly folders: readonly GameFolder[];
  readonly selectedId: string | null;
  /** Partie choisie ; `null` tant qu'elle n'est pas chargée. */
  readonly details: GameDetails | null;
  readonly errorCode: string | null;
  readonly busy: boolean;
  readonly select: (gameId: string) => void;
  /** Lance une action, puis relit l'historique ; rend `false` en cas d'échec. */
  readonly run: (action: () => Promise<void>) => Promise<boolean>;
}

export function useReportsTool(): ReportsToolState {
  const [games, setGames] = useState<readonly PlayedGame[] | null>(null);
  const [folders, setFolders] = useState<readonly GameFolder[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [details, setDetails] = useState<GameDetails | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const selectedRef = useRef<string | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const fail = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) {
      window.close();
      return;
    }
    if (mountedRef.current) {
      setErrorCode(error instanceof ApiError ? error.code : "internal_error");
    }
  }, []);

  /** Charge une partie, si le choix n'a pas changé entre-temps. */
  const loadDetails = useCallback(async (gameId: string): Promise<void> => {
    const loaded = await fetchGameDetails(gameId);
    if (mountedRef.current && selectedRef.current === gameId) {
      setDetails(loaded);
    }
  }, []);

  const reload = useCallback(async (): Promise<void> => {
    try {
      const [list, stored] = await Promise.all([fetchPlayedGames(), fetchFolders()]);
      if (!mountedRef.current) {
        return;
      }
      const current = list.find((game) => game.id === selectedRef.current) ?? list[0] ?? null;
      selectedRef.current = current?.id ?? null;
      setGames(list);
      setFolders(stored);
      setSelectedId(selectedRef.current);
      if (current === null) {
        setDetails(null);
      } else {
        await loadDetails(current.id);
      }
    } catch (error) {
      fail(error);
    }
  }, [fail, loadDetails]);

  useDetachedRealtime(
    REALTIME_EVENTS,
    useCallback(() => void reload(), [reload]),
  );

  const select = useCallback(
    (gameId: string) => {
      selectedRef.current = gameId;
      setSelectedId(gameId);
      setErrorCode(null);
      loadDetails(gameId).catch(fail);
    },
    [fail, loadDetails],
  );

  const run = useCallback(
    async (action: () => Promise<void>): Promise<boolean> => {
      setBusy(true);
      setErrorCode(null);
      try {
        await action();
        await reload();
        return true;
      } catch (error) {
        fail(error);
        return false;
      } finally {
        if (mountedRef.current) {
          setBusy(false);
        }
      }
    },
    [fail, reload],
  );

  // Le détail d'une autre partie ne s'affiche pas sous le nom de la nouvelle.
  const shown = details?.id === selectedId ? details : null;
  return { games, folders, selectedId, details: shown, errorCode, busy, select, run };
}

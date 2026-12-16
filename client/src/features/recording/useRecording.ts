"use client";

/**
 * Enregistrement de la voix du participant pendant une partie.
 *
 * Il démarre avec la partie, suit la pause décidée par le MJ et s'arrête avec
 * elle. Un seul onglet écoute à la fois, pour ne pas transcrire deux fois.
 */
import { useCallback, useEffect, useState } from "react";

import type { CurrentGame } from "@/features/games/api";
import { ApiError } from "@/shared/api/client";

import { sendClip } from "./api";
import { type Microphone, openMicrophone } from "./microphone";
import { SpeechClips } from "./speechClips";
import { UploadQueue } from "./uploadQueue";

/**
 * - `off` : aucune partie en cours ;
 * - `waiting` : autorisation du micro demandée, ou autre onglet déjà à l'écoute ;
 * - `blocked` : micro refusé ou absent.
 */
export type RecordingState = "off" | "paused" | "waiting" | "on" | "blocked";

export interface Recording {
  readonly state: RecordingState;
  /** Les extraits ne sont pas transcrits pour le moment. */
  readonly failing: boolean;
  /** Redemande le micro après un refus. */
  retry(): void;
}

const LOCK_NAME = "hunter:recording";
const REOPEN_DELAY_MS = 1_000;

export function useRecording(game: CurrentGame | null | undefined): Recording {
  const [microphone, setMicrophone] = useState<"waiting" | "on" | "blocked">("waiting");
  const [failing, setFailing] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((current) => current + 1), []);
  const [queue] = useState(
    () =>
      new UploadQueue(sendClip, (error) =>
        // Un extrait illisible ne dit rien de l'état du service.
        setFailing(error instanceof ApiError && error.status !== 422),
      ),
  );

  const gameId = game?.id ?? null;
  const paused = game?.recordingPaused ?? false;

  useEffect(() => {
    if (gameId === null || paused) {
      return;
    }
    const stopped = new AbortController();
    const clips = new SpeechClips((clip) => queue.add({ id: crypto.randomUUID(), gameId, clip }));

    async function listen(): Promise<void> {
      let opened: Microphone | null = null;
      try {
        opened = await openMicrophone(
          (block, at) => clips.push(block, at),
          () => setTimeout(() => !stopped.signal.aborted && retry(), REOPEN_DELAY_MS),
        );
        if (stopped.signal.aborted) {
          return;
        }
        setMicrophone("on");
        await new Promise((resolve) => stopped.signal.addEventListener("abort", resolve));
      } catch (error) {
        console.warn("Micro indisponible", error);
        if (!stopped.signal.aborted) {
          setMicrophone("blocked");
        }
      } finally {
        opened?.close();
      }
    }

    navigator.locks.request(LOCK_NAME, { signal: stopped.signal }, listen).catch(() => undefined);
    return () => {
      stopped.abort();
      clips.flush();
      setMicrophone("waiting");
    };
  }, [gameId, paused, attempt, queue, retry]);

  const state = gameId === null ? "off" : paused ? "paused" : microphone;
  return { state, failing, retry };
}

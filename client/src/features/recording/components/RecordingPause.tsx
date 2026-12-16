"use client";

/** Bouton du MJ qui suspend puis relance l'enregistrement de toute la table. */
import { useState } from "react";

import { labels } from "@/shared/i18n";

import { pauseRecording } from "../api";

interface RecordingPauseProps {
  readonly paused: boolean;
  readonly className: string;
}

export function RecordingPause({ paused, className }: RecordingPauseProps) {
  const text = labels.recording;
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const label = paused ? text.resume : text.pause;

  async function toggle(): Promise<void> {
    setPending(true);
    setFailed(false);
    try {
      await pauseRecording(!paused);
    } catch (error) {
      console.warn("Enregistrement non modifié", error);
      setFailed(true);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className={className}>
      <button
        type="button"
        disabled={pending}
        onClick={() => void toggle()}
        aria-label={label}
        title={label}
        className="border-line bg-panel text-ink hover:border-gold flex size-[34px] cursor-pointer items-center justify-center rounded-xs border transition-colors disabled:cursor-wait disabled:opacity-60"
      >
        <svg viewBox="0 0 16 16" aria-hidden="true" className="size-4" fill="currentColor">
          {paused ? (
            <circle cx="8" cy="8" r="5.5" className="text-danger" />
          ) : (
            <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />
          )}
        </svg>
      </button>
      {failed && (
        <p
          role="alert"
          className="border-danger bg-danger-panel text-danger-bright absolute top-[46px] right-0 rounded-xs border px-3 py-1 text-[15px] whitespace-nowrap"
        >
          {text.failed}
        </p>
      )}
    </div>
  );
}

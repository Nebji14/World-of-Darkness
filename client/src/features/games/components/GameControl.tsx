"use client";

/**
 * Bouton du MJ qui démarre ou arrête la partie. L'arrêt demande confirmation :
 * une partie terminée ne se rouvre pas. Le MJ est ensuite invité à ouvrir
 * l'historique, où le résumé l'attend.
 */
import { useState } from "react";

import { labels } from "@/shared/i18n";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";
import { openReportsTool } from "@/shared/windows/detached";

import { endGame, type CurrentGame, startGame } from "../api";

interface GameControlProps {
  readonly game: CurrentGame | null | undefined;
  readonly className: string;
}

export function GameControl({ game, className }: GameControlProps) {
  const text = labels.games;
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [ended, setEnded] = useState(false);

  if (game === undefined) {
    return null;
  }

  async function run(action: () => Promise<void>): Promise<void> {
    setConfirming(false);
    setPending(true);
    setFailed(false);
    try {
      await action();
    } catch (error) {
      console.warn("Partie non modifiée", error);
      setFailed(true);
    } finally {
      setPending(false);
    }
  }

  async function end(): Promise<void> {
    await endGame();
    setEnded(true);
  }

  const running = game !== null;
  return (
    <div className={className}>
      <button
        type="button"
        disabled={pending}
        onClick={() => (running ? setConfirming(true) : void run(startGame))}
        className={`font-display h-[34px] cursor-pointer rounded-xs border px-4 text-[11px] font-bold tracking-[2px] whitespace-nowrap transition hover:brightness-125 disabled:cursor-wait disabled:opacity-60 ${
          running
            ? "border-line bg-panel text-ink"
            : "from-blood-from to-blood-to border-blood-line text-ink-bright bg-linear-to-b shadow-[0_0_12px_rgb(216_53_44/0.33)]"
        }`}
      >
        {running ? text.end : text.start}
      </button>
      {failed && (
        <p
          role="alert"
          className="border-danger bg-danger-panel text-danger-bright absolute top-[46px] left-0 rounded-xs border px-3 py-1 text-[15px] whitespace-nowrap"
        >
          {text.failed}
        </p>
      )}
      <ConfirmDialog
        open={confirming}
        title={text.endTitle}
        question={text.endQuestion}
        confirmLabel={text.endConfirm}
        cancelLabel={text.endCancel}
        onConfirm={() => void run(end)}
        onCancel={() => setConfirming(false)}
      />
      <ConfirmDialog
        open={ended}
        title={text.endedTitle}
        question={text.endedMessage}
        confirmLabel={text.endedOpen}
        cancelLabel={text.endedLater}
        onConfirm={() => {
          setEnded(false);
          openReportsTool();
        }}
        onCancel={() => setEnded(false)}
      />
    </div>
  );
}

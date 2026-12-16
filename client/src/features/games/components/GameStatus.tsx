/** Statut de la partie dans l'en-tête, le même pour toute la table. */
import { fill, labels } from "@/shared/i18n";
import { since } from "@/shared/format/date";

import type { CurrentGame } from "../api";

interface GameStatusProps {
  readonly game: CurrentGame | null | undefined;
  readonly className: string;
}

export function GameStatus({ game, className }: GameStatusProps) {
  const text = labels.games;
  const running = game !== undefined && game !== null;

  return (
    <p
      role="status"
      className={`bg-panel font-display text-ink absolute top-[17px] flex h-[30px] items-center gap-2 rounded-full border pr-4 pl-3.5 text-[11px] font-bold tracking-[2px] whitespace-nowrap ${
        running ? "border-online/60" : "border-line"
      } ${className}`}
    >
      <span
        aria-hidden="true"
        className={`size-2 rounded-full ${running ? "bg-online" : "bg-ink-faint"}`}
      />
      {running ? fill(text.running, { time: since(game.startedAt).toUpperCase() }) : text.none}
    </p>
  );
}

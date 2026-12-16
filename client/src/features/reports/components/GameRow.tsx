/** Ligne d'une partie jouée : titre, date, nombre de joueurs et état du résumé. */
import { longDate } from "@/shared/format/date";
import { fill, labels } from "@/shared/i18n";

import type { PlayedGame } from "../api";

const BADGE_COLORS = {
  none: "text-ink-muted",
  writing: "text-gold",
  ready: "text-valid",
  empty: "text-ink-muted",
  failed: "text-danger",
} as const;

function playerCount(count: number): string {
  const text = labels.reports;
  if (count === 0) {
    return text.noPlayers;
  }
  return count === 1 ? text.onePlayer : fill(text.players, { count });
}

interface GameRowProps {
  readonly game: PlayedGame;
  readonly selected: boolean;
  readonly onSelect: () => void;
}

export function GameRow({ game, selected, onSelect }: GameRowProps) {
  const text = labels.reports;
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={`w-full cursor-pointer rounded-xs border px-3 py-2 text-left transition-colors ${
        selected ? "border-gold bg-[#1e1813]" : "border-line hover:border-line-strong"
      }`}
    >
      <span className="block truncate text-lg leading-6 font-bold">
        {game.title || text.untitled}
      </span>
      <span className="text-ink-muted block text-sm italic">
        {longDate(game.startedAt)} · {playerCount(game.players)}
      </span>
      <span className={`block text-sm ${BADGE_COLORS[game.status ?? "none"]}`}>
        {text.badge[game.status ?? "none"]}
      </span>
    </button>
  );
}

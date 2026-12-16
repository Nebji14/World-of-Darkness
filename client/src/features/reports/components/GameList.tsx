/** Liste des parties jouées, la plus récente d'abord : titre, date, joueurs et état du résumé. */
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

interface GameListProps {
  readonly games: readonly PlayedGame[];
  readonly selectedId: string | null;
  readonly onSelect: (gameId: string) => void;
}

function playerCount(count: number): string {
  const text = labels.reports;
  if (count === 0) {
    return text.noPlayers;
  }
  return count === 1 ? text.onePlayer : fill(text.players, { count });
}

export function GameList({ games, selectedId, onSelect }: GameListProps) {
  const text = labels.reports;
  return (
    <section
      aria-label={text.listTitle}
      className="border-line bg-panel flex min-h-0 flex-col rounded-xs border px-4 py-5"
    >
      <h2 className="font-display text-gold mb-4 px-1 text-[12px] font-bold tracking-[3px]">
        {text.listTitle}
      </h2>
      {games.length === 0 && <p className="text-ink-faint px-1 text-lg italic">{text.none}</p>}
      <ul className="flex min-h-0 flex-col gap-2 overflow-y-auto">
        {games.map((game) => (
          <li key={game.id}>
            <button
              type="button"
              aria-pressed={game.id === selectedId}
              onClick={() => onSelect(game.id)}
              className={`w-full cursor-pointer rounded-xs border px-3 py-2 text-left transition-colors ${
                game.id === selectedId
                  ? "border-gold bg-[#1e1813]"
                  : "border-line hover:border-line-strong"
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
          </li>
        ))}
      </ul>
    </section>
  );
}

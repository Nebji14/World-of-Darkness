/** Joueurs présents pendant une partie, avec leurs heures d'arrivée et de départ. */
import { clock } from "@/shared/format/date";
import { fill, labels } from "@/shared/i18n";

import type { Participant } from "../api";

export function Attendance({ participants }: { readonly participants: readonly Participant[] }) {
  const text = labels.reports;
  return (
    <section aria-label={text.present} className="border-line-soft border-y py-3">
      <h3 className="font-display text-gold mb-1 text-[11px] font-bold tracking-[3px]">
        {text.present}
      </h3>
      {participants.length === 0 && <p className="text-ink-faint italic">{text.nobody}</p>}
      <ul className="flex flex-wrap gap-x-8 gap-y-1">
        {participants.map((player, index) => (
          <li key={index}>
            <span className="font-bold">{player.name ?? text.formerPlayer}</span>
            {player.character !== null && <span className="italic">, {player.character}</span>}
            <span className="text-ink-muted">
              {" "}
              {player.visits
                .map((visit) =>
                  fill(text.visit, { start: clock(visit.arrivedAt), end: clock(visit.leftAt) }),
                )
                .join(", ")}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

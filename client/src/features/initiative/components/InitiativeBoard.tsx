"use client";

/**
 * Encart d'initiative, en haut au centre de la table.
 *
 * Il s'ouvre chez tous dès le premier jet d'initiative, et la liste se range au
 * fil des suivants ; celui dont c'est le tour est mis en surbrillance. Le MJ
 * passe la main au suivant, ou la donne d'un clic sur une ligne, et ferme
 * l'encart pour tous ; un joueur le masque pour lui seul, jusqu'au prochain jet.
 *
 * Chacun déplace l'encart par sa barre de titre et peut le réduire à cette
 * seule barre, qui annonce alors qui agit.
 */
import { type ReactNode, useState } from "react";

import { fill, labels } from "@/shared/i18n";
import { useDrag } from "@/shared/ui/useDrag";

import {
  closeInitiative,
  type InitiativeBoard,
  nextInitiativeTurn,
  selectInitiativeTurn,
} from "../api";
import { InitiativeRow } from "./InitiativeRow";

const GM_BUTTON =
  "font-display cursor-pointer rounded-xs border px-3 py-1.5 text-[10px] font-bold tracking-[2px] hover:brightness-125 disabled:cursor-wait disabled:opacity-50";
const WINDOW_BUTTON =
  "text-ink-muted hover:text-ink flex size-7 shrink-0 cursor-pointer items-center justify-center rounded-sm text-[14px] hover:bg-white/10";

interface InitiativeBoardProps {
  readonly board: InitiativeBoard;
  readonly isGm: boolean;
}

/** Empreinte de l'ordre affiché : un nouveau jet fait réapparaître l'encart masqué. */
function signature(board: InitiativeBoard): string {
  return board.entries.map((entry) => `${entry.characterId}:${entry.total}`).join("|");
}

export function InitiativeBoardView({ board, isGm }: InitiativeBoardProps) {
  const [hidden, setHidden] = useState<string | null>(null);
  if (board.entries.length === 0 || (!isGm && hidden === signature(board))) {
    return null;
  }
  return <TurnOrder board={board} isGm={isGm} onHide={() => setHidden(signature(board))} />;
}

interface FloatingProps {
  readonly title: string;
  readonly tone: string;
  readonly frame: string;
  /** Résumé montré dans la barre une fois l'encart réduit. */
  readonly summary: string;
  /** Bouton de fermeture : pour tous chez le MJ, pour soi chez un joueur. */
  readonly closer: ReactNode;
  readonly children: ReactNode;
}

/** Fenêtre flottante : barre de titre qui sert de poignée, réduction, fermeture. */
function Floating({ title, tone, frame, summary, closer, children }: FloatingProps) {
  const text = labels.dice.initiativeBoard;
  const { panel, handlers } = useDrag();
  const [minimized, setMinimized] = useState(false);

  return (
    <section
      ref={panel}
      aria-label={title}
      className={`animate-toast-in bg-night/95 fixed inset-x-0 top-24 z-[55] mx-auto rounded-md border shadow-[0_16px_40px_rgb(0_0_0/0.85)] ${frame}`}
    >
      <header className="flex items-center gap-1 py-1 pr-1.5 pl-4">
        <div
          {...handlers}
          title={text.move}
          className="flex min-w-0 flex-1 cursor-move touch-none items-baseline gap-3 py-1.5 select-none"
        >
          <h2 className={`font-display shrink-0 text-[12px] font-bold tracking-[3px] ${tone}`}>
            ⚔ {title}
          </h2>
          {minimized && <span className="text-ink-muted truncate text-sm italic">{summary}</span>}
        </div>
        <button
          type="button"
          onClick={() => setMinimized((current) => !current)}
          aria-expanded={!minimized}
          aria-label={minimized ? text.restore : text.minimize}
          title={minimized ? text.restore : text.minimize}
          className={WINDOW_BUTTON}
        >
          {minimized ? "▢" : "–"}
        </button>
        {closer}
      </header>
      {!minimized && <div className="px-5 pb-4">{children}</div>}
    </section>
  );
}

function TurnOrder({
  board,
  isGm,
  onHide,
}: InitiativeBoardProps & { readonly onHide: () => void }) {
  const text = labels.dice.initiativeBoard;
  const [busy, run] = useGmCommand();
  const active = board.entries.find((entry) => entry.characterId === board.activeId);
  return (
    <Floating
      title={text.title}
      tone="text-gold"
      frame="border-gold w-[min(420px,calc(100vw-32px))] shadow-[0_0_40px_rgb(201_176_106/0.25),0_16px_40px_rgb(0_0_0/0.85)]"
      summary={active === undefined ? "" : fill(text.first, { name: active.name })}
      closer={isGm ? <CloseForAll /> : <HideButton onHide={onHide} />}
    >
        <div className="flex flex-col gap-3">
          <ol className="flex flex-col gap-1.5">
            {board.entries.map((entry, index) => (
              <InitiativeRow
                key={entry.characterId}
                entry={entry}
                index={index}
                active={entry.characterId === board.activeId}
                busy={busy}
                onPick={isGm ? () => run(() => selectInitiativeTurn(entry.characterId)) : undefined}
              />
            ))}
          </ol>
          {isGm && (
            <div className="flex justify-end">
              <button
                type="button"
                disabled={busy}
                onClick={() => run(nextInitiativeTurn)}
                title={text.nextHint}
                className={`${GM_BUTTON} border-gold text-gold`}
              >
                {text.next} ▶
              </button>
            </div>
          )}
        </div>
    </Floating>
  );
}

/** Lance une commande du MJ ; un échec est seulement journalisé, l'encart suit le serveur. */
function useGmCommand(): readonly [boolean, (action: () => Promise<void>) => void] {
  const [busy, setBusy] = useState(false);
  function run(action: () => Promise<void>): void {
    setBusy(true);
    action()
      .catch((error: unknown) => console.warn("Initiative non changée", error))
      .finally(() => setBusy(false));
  }
  return [busy, run] as const;
}

function CloseForAll() {
  const text = labels.dice.initiativeBoard;
  const [busy, run] = useGmCommand();
  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => run(closeInitiative)}
      aria-label={text.closeHint}
      title={text.closeHint}
      className={`${WINDOW_BUTTON} hover:text-danger`}
    >
      ✕
    </button>
  );
}

function HideButton({ onHide }: { readonly onHide: () => void }) {
  const text = labels.dice.initiativeBoard;
  return (
    <button
      type="button"
      onClick={onHide}
      aria-label={text.hide}
      title={text.hide}
      className={WINDOW_BUTTON}
    >
      ✕
    </button>
  );
}

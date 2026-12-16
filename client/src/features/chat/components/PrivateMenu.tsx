"use client";

/**
 * Bouton « Privé » du chat et son menu : reprendre une conversation commencée,
 * ou écrire à un autre participant.
 *
 * Le bouton s'éclaire en turquoise quand un message privé attend, et le menu
 * montre de qui il vient.
 */
import { useId } from "react";

import { labels } from "@/shared/i18n";

import { unreadOf, useChatAlerts } from "../alerts";
import { type Contact, privateKey } from "../conversation";
import { privateMenu, usePrivateThreads } from "../privateThreads";
import { UnreadLight } from "./UnreadLight";

interface PrivateMenuProps {
  /** Interlocuteur de la conversation affichée, `null` hors d'un échange privé. */
  readonly activePeer: string | null;
  /** Interlocuteurs possibles, le lecteur exclu. */
  readonly contacts: readonly Contact[];
  readonly onPick: (peerId: string) => void;
}

const BUTTON =
  "font-display mb-1 flex h-7 [anchor-name:--chat-private] shrink-0 cursor-pointer items-center gap-1.5 rounded-md border px-2 text-[9px] font-bold tracking-[1.5px] transition";
const WAITING =
  "border-private bg-private/15 text-private shadow-[0_0_14px_rgb(53_208_196/0.55)] hover:bg-private/25";
const ACTIVE = "border-gold bg-gold/25 text-gold";
const IDLE = "border-gold/50 bg-gold/10 text-gold hover:bg-gold/20";

export function PrivateMenu({ activePeer, contacts, onPick }: PrivateMenuProps) {
  const text = labels.chat;
  const menuId = useId();
  const unread = useChatAlerts((state) => state.unread);
  const threads = usePrivateThreads((state) => state.threads);
  const { ongoing, others } = privateMenu(threads, contacts);
  const waiting = ongoing.reduce((sum, { id }) => sum + unreadOf(unread, privateKey(id)), 0);
  const tone = waiting > 0 ? WAITING : activePeer === null ? IDLE : ACTIVE;

  const section = (title: string, people: readonly Contact[]) =>
    people.length > 0 && (
      <section aria-label={title}>
        <h3 className="font-display text-gold px-2 pt-1.5 pb-1 text-[10px] font-bold tracking-[2px]">
          {title.toUpperCase()}
        </h3>
        <ul className="flex flex-col">
          {people.map((contact) => (
            <ContactRow
              key={contact.id}
              contact={contact}
              menuId={menuId}
              current={contact.id === activePeer}
              unread={unreadOf(unread, privateKey(contact.id))}
              onPick={() => onPick(contact.id)}
            />
          ))}
        </ul>
      </section>
    );

  return (
    <>
      <button
        type="button"
        popoverTarget={menuId}
        title={text.privateOpen}
        className={`${BUTTON} ${tone}`}
      >
        <span aria-hidden="true" className="text-[13px]">
          🔒
        </span>
        {text.privateButton}
        {waiting > 0 && <UnreadLight count={waiting} isPrivate />}
        <span aria-hidden="true">▾</span>
      </button>
      <div
        id={menuId}
        popover="auto"
        className="border-gold/40 inset-auto m-0 mt-1.5 max-h-[min(420px,60vh)] w-[260px] overflow-y-auto [position-anchor:--chat-private] [top:anchor(bottom)] [right:anchor(right)] rounded-lg border bg-[rgb(20_16_13/0.98)] p-2 shadow-[0_14px_40px_rgb(0_0_0/0.85)]"
      >
        {section(text.privateOngoing, ongoing)}
        {section(text.privateNewTitle, others)}
        {ongoing.length + others.length === 0 && (
          <p className="text-ink-faint p-2 text-sm italic">{text.privateNone}</p>
        )}
      </div>
    </>
  );
}

interface ContactRowProps {
  readonly contact: Contact;
  readonly menuId: string;
  readonly current: boolean;
  readonly unread: number;
  readonly onPick: () => void;
}

function ContactRow({ contact, menuId, current, unread, onPick }: ContactRowProps) {
  return (
    <li>
      <button
        type="button"
        popoverTarget={menuId}
        popoverTargetAction="hide"
        aria-current={current ? "true" : undefined}
        onClick={onPick}
        className={`flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-left text-[16px] ${
          current ? "bg-gold/15 text-ink-bright" : "text-ink hover:bg-gold/10"
        }`}
      >
        <span className="min-w-0 flex-1 truncate">{contact.name}</span>
        {contact.isGm && (
          <span className="font-display text-copper text-[9px] tracking-[2px]">
            {labels.chat.privateGm}
          </span>
        )}
        {unread > 0 && <UnreadLight count={unread} isPrivate />}
      </button>
    </li>
  );
}

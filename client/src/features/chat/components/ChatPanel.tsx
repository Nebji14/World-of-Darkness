"use client";

/**
 * Chat de la table, avec la rubrique des messages du MJ et les échanges privés.
 *
 * Replié : en bas à droite, avec les derniers messages de la table et la
 * saisie. Déroulé : le panneau s'agrandit vers le haut, avec les onglets de la
 * table et de la rubrique du MJ, le menu des échanges privés, les épingles,
 * tout l'historique et les actions sur les messages. Seul le MJ écrit dans sa
 * rubrique ; chacun de ses messages fait vibrer et sonner le chat de toute
 * la table, le sien compris. Tout message d'un autre fait briller le chat un instant, et un
 * voyant signale les fils non lus.
 */
import { useEffect, useState } from "react";

import { fill, labels } from "@/shared/i18n";

import { unreadOf, useChatAlerts } from "../alerts";
import { type Contact, type ConversationKey, peerOf, privateKey } from "../conversation";
import { privateMenu, usePrivateThreads } from "../privateThreads";
import { playGmRing } from "../ringtone";
import { chatStoreOf, useChatStore } from "../store";
import { ChatComposer } from "./ChatComposer";
import { ChatHistory } from "./ChatHistory";
import { ChatTabs } from "./ChatTabs";
import { MessageRow } from "./MessageRow";
import { PinnedStrip } from "./PinnedStrip";
import { UnreadLight } from "./UnreadLight";

interface ChatPanelProps {
  readonly viewerId: string;
  readonly viewerIsGm: boolean;
  /** Nom affiché du MJ, qui donne son nom à sa rubrique. */
  readonly gmName: string;
  /** Interlocuteurs possibles d'un échange privé, le lecteur exclu. */
  readonly contacts: readonly Contact[];
}

/** Nombre de messages gardés dans l'aperçu replié ; le cadre masque ceux qui dépassent. */
const PREVIEW_COUNT = 6;

/** « MESSAGES D'AXEL », « MESSAGES DE TOM » : élision devant une voyelle. */
function gmTabLabel(gmName: string): string {
  const name = gmName.toUpperCase();
  const template = /^[AEIOUYÀÂÉÈÊÎÔÛ]/.test(name) ? labels.chat.gmTabElided : labels.chat.gmTab;
  return fill(template, { name });
}

/**
 * Fait sonner et vibrer le chat à chaque message du MJ dans sa rubrique.
 *
 * @returns l'état de la vibration et la fonction qui l'arrête en fin d'animation.
 */
function useGmRing(): readonly [boolean, () => void] {
  const ring = useChatAlerts((state) => state.ring);
  const [buzzing, setBuzzing] = useState(false);
  const [heard, setHeard] = useState(ring);
  if (ring !== heard) {
    setHeard(ring);
    setBuzzing(ring > 0);
  }
  useEffect(() => {
    if (ring > 0) {
      void playGmRing();
    }
  }, [ring]);
  return [buzzing, () => setBuzzing(false)] as const;
}

export function ChatPanel({ viewerId, viewerIsGm, gmName, contacts }: ChatPanelProps) {
  const text = labels.chat;
  const [expanded, setExpanded] = useState(false);
  const [active, setActive] = useState<ConversationKey>("table");
  const unread = useChatAlerts((state) => state.unread);
  const ping = useChatAlerts((state) => state.ping);
  const markRead = useChatAlerts((state) => state.markRead);
  const ringOwn = useChatAlerts((state) => state.ringOwn);
  const threads = usePrivateThreads((state) => state.threads);
  const markThreadRead = usePrivateThreads((state) => state.markRead);
  const [buzzing, stopBuzzing] = useGmRing();
  const tableMessages = useChatStore((state) => state.messages);
  const tablePending = useChatStore((state) => state.pending);
  const useActive = chatStoreOf(active);
  const messages = useActive((state) => state.messages);
  const pending = useActive((state) => state.pending);
  const send = useActive((state) => state.send);
  const sendToTable = useChatStore((state) => state.send);
  const gmLabel = gmTabLabel(gmName);
  const peer = peerOf(active);
  const { ongoing, others } = privateMenu(threads, contacts);
  const peerName =
    [...ongoing, ...others].find((contact) => contact.id === peer)?.name ?? text.privateFormer;
  const waiting = ongoing.filter(({ id }) => unreadOf(unread, privateKey(id)) > 0);
  const latestWaiting = waiting[0];

  // Le fil regardé est lu, y compris ce qui y arrive pendant qu'on le regarde.
  useEffect(() => {
    if (!expanded) {
      return;
    }
    if (peer === null) {
      markRead(active);
    } else {
      markThreadRead(peer);
    }
  }, [expanded, active, peer, unread, markRead, markThreadRead]);

  // L'historique d'un échange privé se charge quand on l'ouvre.
  useEffect(() => {
    if (peer !== null) {
      void chatStoreOf(active)
        .getState()
        .loadLatest()
        .catch(() => undefined);
    }
  }, [active, peer]);

  function open(target: ConversationKey): void {
    setActive(target);
    setExpanded(true);
  }

  return (
    <section
      aria-label={text.title}
      onPointerDown={() => !expanded && markRead("table")}
      onAnimationEnd={(event) => event.target === event.currentTarget && stopBuzzing()}
      className={`border-line absolute right-4 bottom-3.5 z-20 flex flex-col overflow-hidden rounded-md border transition-[width,height,box-shadow,background-color] duration-[450ms] ease-[cubic-bezier(0.2,0.8,0.2,1)] motion-reduce:transition-none ${
        buzzing ? "animate-phone-buzz" : ""
      } ${
        expanded
          ? "h-[calc(100%-126px)] w-[400px] bg-[rgb(14_11_10/0.98)] shadow-[0_16px_40px_rgb(0_0_0/0.87)]"
          : "h-[220px] w-[310px] bg-[rgb(14_11_10/0.96)] shadow-[0_10px_24px_rgb(0_0_0/0.67)]"
      }`}
    >
      {ping > 0 && (
        <span
          key={ping}
          aria-hidden="true"
          className="animate-chat-ping pointer-events-none absolute inset-0 z-10 rounded-md"
        />
      )}
      <header
        className={`flex shrink-0 items-center justify-between gap-3 ${
          expanded ? "h-[34px] pr-3.5 pl-4" : "border-line-soft h-[34px] border-b pr-2.5 pl-3.5"
        }`}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <h2 className="font-display text-gold text-[11px] font-bold tracking-[3px]">
            {text.title}
          </h2>
          {!expanded && unreadOf(unread, "table") > 0 && (
            <UnreadLight count={unreadOf(unread, "table")} />
          )}
          {!expanded && unreadOf(unread, "gm") > 0 && (
            <button
              type="button"
              onClick={() => open("gm")}
              className="font-display text-copper-light flex cursor-pointer items-center gap-1.5 truncate text-[9px] font-bold tracking-[1.5px]"
            >
              ✉ {gmLabel}
              <UnreadLight count={unreadOf(unread, "gm")} />
            </button>
          )}
          {!expanded && latestWaiting !== undefined && (
            <button
              type="button"
              onClick={() => open(privateKey(latestWaiting.id))}
              aria-label={fill(text.privateFrom, { name: latestWaiting.name })}
              title={fill(text.privateFrom, { name: latestWaiting.name })}
              className="flex cursor-pointer items-center gap-1 text-[13px]"
            >
              <span aria-hidden="true">🔒</span>
              <UnreadLight
                count={waiting.reduce((sum, { id }) => sum + unreadOf(unread, privateKey(id)), 0)}
                isPrivate
              />
            </button>
          )}
        </div>
        <button
          type="button"
          onClick={() => setExpanded((current) => !current)}
          aria-expanded={expanded}
          className="font-display text-ink-muted hover:text-ink flex shrink-0 cursor-pointer items-center gap-1.5 text-[9px] font-bold tracking-[2px]"
        >
          {expanded ? text.collapse : text.expand}
          <svg
            viewBox="0 0 10 6"
            aria-hidden="true"
            className={`h-1.5 w-2.5 transition-transform duration-300 ${expanded ? "rotate-180" : ""}`}
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
          >
            <path d="M1 5l4-4 4 4" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </header>

      {expanded ? (
        <>
          <ChatTabs active={active} gmTabLabel={gmLabel} contacts={contacts} onSelect={setActive} />
          {peer === null ? (
            <PinnedStrip viewerIsGm={viewerIsGm} />
          ) : (
            <p className="text-ink-muted border-line-soft border-b px-4 py-1.5 text-sm italic">
              🔒 {fill(text.privateHint, { name: peerName })}
            </p>
          )}
          <ChatHistory
            key={active}
            channel={active}
            messages={messages}
            pending={pending}
            viewerId={viewerId}
            viewerIsGm={viewerIsGm}
          />
        </>
      ) : (
        <div className="animate-chat-content flex min-h-0 flex-1 flex-col justify-end gap-[5px] overflow-hidden px-3.5 pt-2 pb-2.5">
          {tableMessages.slice(-PREVIEW_COUNT).map((message) => (
            <MessageRow
              key={message.id}
              message={message}
              canModerate={false}
              interactive={false}
            />
          ))}
          {tablePending.map((item) => (
            <p key={item.clientToken} className="text-ink-muted text-[15px] leading-[18px] italic">
              {item.body}
            </p>
          ))}
        </div>
      )}

      {expanded && active === "gm" && !viewerIsGm ? (
        <p className="text-ink-faint mx-4 mb-3 text-sm italic">
          {fill(text.gmOnly, { name: gmName })}
        </p>
      ) : (
        <ChatComposer
          onSend={(body) => {
            // La sonnerie retentit pour toute la table, le MJ qui écrit compris.
            if (expanded && active === "gm") {
              ringOwn();
            }
            (expanded ? send : sendToTable)(body);
          }}
          className={expanded ? "mx-3 mb-3 h-10" : "mx-2.5 mb-2.5 h-9"}
        />
      )}
    </section>
  );
}

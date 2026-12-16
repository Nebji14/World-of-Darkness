"use client";

/**
 * Barre du chat déroulé : les onglets de la table et de la rubrique du MJ, et
 * le bouton « Privé » qui mène à toutes les conversations privées.
 *
 * L'onglet actif se fond dans le panneau, comme un classeur. Un voyant rouge
 * respire sur l'onglet qui a des messages non lus.
 */
import { labels } from "@/shared/i18n";

import { unreadOf, useChatAlerts } from "../alerts";
import { type Contact, type ConversationKey, peerOf, privateKey } from "../conversation";
import { PrivateMenu } from "./PrivateMenu";
import { UnreadLight } from "./UnreadLight";

interface ChatTabsProps {
  readonly active: ConversationKey;
  readonly gmTabLabel: string;
  /** Interlocuteurs possibles, le lecteur exclu. */
  readonly contacts: readonly Contact[];
  readonly onSelect: (key: ConversationKey) => void;
}

const TAB =
  "font-display relative -mb-px flex h-[34px] shrink-0 cursor-pointer items-center gap-1.5 rounded-t-md border border-b-0 px-3 text-[10px] font-bold tracking-[2px] whitespace-nowrap transition";
const ACTIVE = "border-line bg-[rgb(14_11_10)] text-gold";
const IDLE =
  "border-transparent bg-white/[0.03] text-ink-muted hover:bg-white/[0.07] hover:text-ink";

export function ChatTabs({ active, gmTabLabel, contacts, onSelect }: ChatTabsProps) {
  const unread = useChatAlerts((state) => state.unread);
  const tabs: readonly { key: ConversationKey; label: string; tone: string }[] = [
    { key: "table", label: labels.chat.title, tone: "" },
    { key: "gm", label: `✉ ${gmTabLabel}`, tone: "text-copper-light" },
  ];

  return (
    <div className="border-line flex items-end gap-1 border-b px-2 pt-1.5">
      <div
        role="tablist"
        aria-label={labels.chat.tabsLabel}
        className="flex min-w-0 flex-1 items-end gap-1 overflow-x-auto [scrollbar-width:none]"
      >
        {tabs.map(({ key, label, tone }) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={active === key}
            onClick={() => onSelect(key)}
            className={`${TAB} ${active === key ? `${ACTIVE} ${tone}` : IDLE}`}
          >
            {label}
            {active !== key && unreadOf(unread, key) > 0 && (
              <UnreadLight count={unreadOf(unread, key)} />
            )}
          </button>
        ))}
      </div>
      <PrivateMenu
        activePeer={peerOf(active)}
        contacts={contacts}
        onPick={(peerId) => onSelect(privateKey(peerId))}
      />
    </div>
  );
}

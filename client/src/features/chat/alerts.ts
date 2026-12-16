/**
 * Messages non lus de chaque fil, et signaux d'arrivée.
 *
 * Un message reçu d'un autre participant allume le voyant de son fil jusqu'à
 * ce que le lecteur le regarde, et fait briller le chat un instant pour attirer
 * l'œil. Un message du MJ dans sa rubrique fait en plus vibrer le chat et
 * sonner, chez les joueurs.
 */
import { create } from "zustand";

import type { ConversationKey } from "./conversation";

interface AlertsState {
  readonly unread: Readonly<Partial<Record<ConversationKey, number>>>;
  /** Croît à chaque message d'un autre : déclenche l'éclat du chat. */
  readonly ping: number;
  /** Croît à chaque message du MJ dans sa rubrique : déclenche vibration et sonnerie. */
  readonly ring: number;
  noteIncoming(key: ConversationKey, ring: boolean): void;
  markRead(key: ConversationKey): void;
  /** Reprend le nombre de non-lus tenu par le serveur, sans éclat ni sonnerie. */
  setUnread(key: ConversationKey, count: number): void;
  /** Fait sonner le chat de celui qui vient d'écrire dans la rubrique du MJ. */
  ringOwn(): void;
  reset(): void;
}

export const useChatAlerts = create<AlertsState>()((set) => ({
  unread: {},
  ping: 0,
  ring: 0,

  noteIncoming(key, ring) {
    set((state) => ({
      unread: { ...state.unread, [key]: (state.unread[key] ?? 0) + 1 },
      ping: state.ping + 1,
      ring: ring ? state.ring + 1 : state.ring,
    }));
  },

  markRead(key) {
    set((state) =>
      (state.unread[key] ?? 0) === 0 ? state : { unread: { ...state.unread, [key]: 0 } },
    );
  },

  setUnread(key, count) {
    set((state) => ({ unread: { ...state.unread, [key]: count } }));
  },

  ringOwn() {
    set((state) => ({ ring: state.ring + 1 }));
  },

  reset() {
    set({ unread: {}, ping: 0, ring: 0 });
  },
}));

/** Nombre de messages non lus d'un fil. */
export function unreadOf(
  unread: Readonly<Partial<Record<ConversationKey, number>>>,
  key: ConversationKey,
): number {
  return unread[key] ?? 0;
}

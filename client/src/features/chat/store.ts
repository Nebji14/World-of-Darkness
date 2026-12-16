/**
 * État d'un fil du chat : messages connus, historique et envois en attente.
 *
 * Un envoi est d'abord placé en attente, puis transmis. Si le réseau est
 * coupé, il reste en attente et repart seul au retour de la connexion, sans
 * ressaisie ni doublon.
 */
import { create, type StoreApi, type UseBoundStore } from "zustand";

import { ApiError } from "@/shared/api/client";

import { type ChatMessage, fetchHistory, sendMessage, type Target } from "./api";
import { type ConversationKey, peerOf } from "./conversation";

export interface PendingMessage {
  /** Jeton d'envoi, rejoué à l'identique à chaque tentative. */
  readonly clientToken: string;
  readonly body: string;
  /** Code de l'erreur qui a définitivement refusé l'envoi, `null` s'il est en attente. */
  readonly errorCode: string | null;
}

interface ChatState {
  /** Messages connus, dans l'ordre chronologique. */
  readonly messages: readonly ChatMessage[];
  readonly hasMore: boolean;
  readonly loadingOlder: boolean;
  readonly pending: readonly PendingMessage[];
  /** Ajoute un message ou remplace sa version précédente (création, modification, suppression). */
  upsert(message: ChatMessage): void;
  /** Affiche le nouveau nom d'un participant sur ses messages. */
  renameAuthor(authorId: string, displayName: string): void;
  /** Retire le nom d'un compte supprimé de ses messages. */
  forgetAuthor(authorId: string): void;
  /** Recharge les messages les plus récents ; appelé à chaque (re)connexion. */
  loadLatest(): Promise<void>;
  /** Charge la page qui précède le plus ancien message connu. */
  loadOlder(): Promise<void>;
  /** Place un message en attente et tente de l'envoyer. */
  send(body: string): void;
  /** Tente d'envoyer tous les messages en attente, dans l'ordre. */
  flushPending(): Promise<void>;
  /** Abandonne un envoi refusé. */
  discardPending(clientToken: string): void;
  reset(): void;
}

function byPosition(a: ChatMessage, b: ChatMessage): number {
  return a.position - b.position;
}

/** Fusionne deux listes de messages ; à identifiant égal, `incoming` l'emporte. */
function merge(known: readonly ChatMessage[], incoming: readonly ChatMessage[]): ChatMessage[] {
  const byId = new Map(known.map((message) => [message.id, message]));
  incoming.forEach((message) => byId.set(message.id, message));
  return [...byId.values()].sort(byPosition);
}

export type ChatStore = UseBoundStore<StoreApi<ChatState>>;

function createChatStore(target: Target): ChatStore {
  let flushing = false;
  return create<ChatState>()((set, get) => ({
    messages: [],
    hasMore: false,
    loadingOlder: false,
    pending: [],

    upsert(message) {
      set((state) => ({ messages: merge(state.messages, [message]) }));
    },

    renameAuthor(authorId, displayName) {
      set((state) => ({
        messages: state.messages.map((message) =>
          message.author.id === authorId
            ? { ...message, author: { ...message.author, displayName } }
            : message,
        ),
      }));
    },

    forgetAuthor(authorId) {
      set((state) => ({
        messages: state.messages.map((message) =>
          message.author.id === authorId
            ? { ...message, author: { ...message.author, id: null, displayName: "" } }
            : message,
        ),
      }));
    },

    async loadLatest() {
      const page = await fetchHistory(target);
      set((state) => {
        const newestKnown = state.messages.at(-1)?.position ?? 0;
        const oldestLoaded = page.messages[0]?.position ?? 0;
        // Trop de messages manqués pour raccorder les deux listes : on repart de la page récente.
        const disjoint = state.messages.length > 0 && page.hasMore && oldestLoaded > newestKnown;
        if (disjoint || state.messages.length === 0) {
          return { messages: [...page.messages], hasMore: page.hasMore };
        }
        // Un message reçu avant l'ouverture du fil ne dit rien de ce qui le précède :
        // c'est la page la plus ancienne qui sait s'il en reste.
        const oldestKnown = state.messages[0]?.position ?? 0;
        const reachesBack = page.messages.length > 0 && oldestLoaded <= oldestKnown;
        return {
          messages: merge(state.messages, page.messages),
          hasMore: reachesBack ? page.hasMore : state.hasMore,
        };
      });
    },

    async loadOlder() {
      const { messages, hasMore, loadingOlder } = get();
      const oldest = messages[0];
      if (!hasMore || loadingOlder || oldest === undefined) {
        return;
      }
      set({ loadingOlder: true });
      try {
        const page = await fetchHistory(target, oldest.position);
        set((state) => ({
          messages: merge(state.messages, page.messages),
          hasMore: page.hasMore,
        }));
      } finally {
        set({ loadingOlder: false });
      }
    },

    send(body) {
      const clientToken = crypto.randomUUID();
      set((state) => ({ pending: [...state.pending, { clientToken, body, errorCode: null }] }));
      void get().flushPending();
    },

    async flushPending() {
      if (flushing) {
        return;
      }
      flushing = true;
      try {
        // La file est relue à chaque tour : un message ajouté pendant un envoi part à la suite.
        for (;;) {
          const item = get().pending.find((entry) => entry.errorCode === null);
          if (item === undefined) {
            return;
          }
          try {
            const message = await sendMessage(item.clientToken, item.body, target);
            set((state) => ({
              messages: merge(state.messages, [message]),
              pending: state.pending.filter((entry) => entry.clientToken !== item.clientToken),
            }));
          } catch (error) {
            const code = error instanceof ApiError ? error.code : "internal_error";
            if (code === "network_error" || code === "service_unavailable") {
              // L'ordre des messages est préservé : les suivants attendent aussi.
              return;
            }
            set((state) => ({
              pending: state.pending.map((entry) =>
                entry.clientToken === item.clientToken ? { ...entry, errorCode: code } : entry,
              ),
            }));
          }
        }
      } finally {
        flushing = false;
      }
    },

    discardPending(clientToken) {
      set((state) => ({
        pending: state.pending.filter((entry) => entry.clientToken !== clientToken),
      }));
    },

    reset() {
      set({ messages: [], hasMore: false, loadingOlder: false, pending: [] });
    },
  }));
}

function targetOf(key: ConversationKey): Target {
  const peerId = peerOf(key);
  return peerId === null
    ? { channel: key === "gm" ? "gm" : "table" }
    : { channel: "private", peerId };
}

/** Une file par fil : chacun a son historique et ses envois en attente. */
const stores = new Map<ConversationKey, ChatStore>();

/** File d'un fil, créée à la première demande (échange privé ouvert ou reçu). */
export function chatStoreOf(key: ConversationKey): ChatStore {
  let store = stores.get(key);
  if (store === undefined) {
    store = createChatStore(targetOf(key));
    stores.set(key, store);
  }
  return store;
}

/** Fils connus de cet écran, table et rubrique du MJ comprises. */
export function knownConversations(): readonly ConversationKey[] {
  chatStoreOf("table");
  chatStoreOf("gm");
  return [...stores.keys()];
}

/** Fil de la table, le plus utilisé. */
export const useChatStore = chatStoreOf("table");

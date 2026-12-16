/**
 * Échanges privés du lecteur, anciens et en cours.
 *
 * La liste vient du serveur à chaque connexion : une conversation se retrouve
 * toujours, et le voyant d'un message reçu hors connexion est rallumé. Les
 * messages reçus ensuite la tiennent à jour.
 */
import { create } from "zustand";

import { ApiError, apiRequest, isRecord } from "@/shared/api/client";

import { unreadOf, useChatAlerts } from "./alerts";
import { type Contact, privateKey } from "./conversation";

export interface PrivateThread {
  readonly peer: Contact;
  /** Rang du dernier message : range les échanges et sert de repère de lecture. */
  readonly lastPosition: number;
}

interface FetchedThread extends PrivateThread {
  readonly unread: number;
}

interface PrivateThreadsState {
  readonly threads: readonly PrivateThread[];
  /** Relit les échanges et leurs messages non lus ; un échec garde la liste connue. */
  load(): Promise<void>;
  /** Note le dernier message d'un échange, commencé ou nouveau. */
  note(thread: PrivateThread): void;
  /** Éteint le voyant d'un échange, ici et pour les prochaines connexions. */
  markRead(peerId: string): void;
  /** Oublie l'échange avec un compte supprimé. */
  forget(peerId: string): void;
  reset(): void;
}

function parseThread(data: unknown): FetchedThread {
  if (
    !isRecord(data) ||
    typeof data.peer_id !== "string" ||
    typeof data.peer_name !== "string" ||
    typeof data.last_position !== "number" ||
    typeof data.unread !== "number"
  ) {
    throw new ApiError(502, "internal_error");
  }
  return {
    peer: { id: data.peer_id, name: data.peer_name, isGm: data.peer_role === "gm" },
    lastPosition: data.last_position,
    unread: data.unread,
  };
}

function parseThreads(data: unknown): readonly FetchedThread[] {
  if (!Array.isArray(data)) {
    throw new ApiError(502, "internal_error");
  }
  return data.map(parseThread);
}

/** Place un échange dans la liste, du plus récent au plus ancien. */
function place(
  threads: readonly PrivateThread[],
  thread: PrivateThread,
): readonly PrivateThread[] {
  const others = threads.filter((known) => known.peer.id !== thread.peer.id);
  return [...others, thread].sort((a, b) => b.lastPosition - a.lastPosition);
}

export const usePrivateThreads = create<PrivateThreadsState>()((set, get) => ({
  threads: [],

  async load() {
    const fetched = await apiRequest("/api/chat/private", { parse: parseThreads });
    fetched.forEach(({ peer, lastPosition, unread }) => {
      const known = get().threads.find((thread) => thread.peer.id === peer.id);
      // Un message arrivé pendant la lecture de la liste est plus récent qu'elle.
      if (known === undefined || known.lastPosition <= lastPosition) {
        set((state) => ({ threads: place(state.threads, { peer, lastPosition }) }));
        useChatAlerts.getState().setUnread(privateKey(peer.id), unread);
      }
    });
  },

  note(thread) {
    const known = get().threads.find((item) => item.peer.id === thread.peer.id);
    if (known === undefined || known.lastPosition < thread.lastPosition) {
      set((state) => ({ threads: place(state.threads, thread) }));
    }
  },

  markRead(peerId) {
    const key = privateKey(peerId);
    const alerts = useChatAlerts.getState();
    const thread = get().threads.find((item) => item.peer.id === peerId);
    if (unreadOf(alerts.unread, key) === 0) {
      return;
    }
    alerts.markRead(key);
    if (thread !== undefined) {
      // En cas d'échec, le voyant se rallume simplement à la prochaine connexion.
      apiRequest(`/api/chat/private/${peerId}/read`, {
        method: "PUT",
        body: { position: thread.lastPosition },
      }).catch((error: unknown) => console.warn("Lecture non enregistrée", error));
    }
  },

  forget(peerId) {
    set((state) => ({ threads: state.threads.filter((thread) => thread.peer.id !== peerId) }));
    useChatAlerts.getState().markRead(privateKey(peerId));
  },

  reset() {
    set({ threads: [] });
  },
}));

/**
 * Contenu du menu « Privé » : les échanges commencés, du plus récent au plus
 * ancien, puis les autres participants à qui écrire.
 *
 * Le nom vient de la table quand l'interlocuteur y est : il suit ses changements.
 */
export function privateMenu(
  threads: readonly PrivateThread[],
  contacts: readonly Contact[],
): { readonly ongoing: readonly Contact[]; readonly others: readonly Contact[] } {
  const started = new Set(threads.map(({ peer }) => peer.id));
  return {
    ongoing: threads.map(
      ({ peer }) => contacts.find((contact) => contact.id === peer.id) ?? peer,
    ),
    others: contacts.filter((contact) => !started.has(contact.id)),
  };
}

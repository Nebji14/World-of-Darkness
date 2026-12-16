"use client";

/**
 * Synchronisation du chat avec le serveur.
 *
 * - Chaque événement `chat.message` met à jour le message concerné, dans son
 *   fil : création, modification ou suppression. Un message nouveau d'un
 *   autre participant allume le voyant de son fil ; celui du MJ dans sa
 *   rubrique fait aussi sonner le chat des joueurs. Un message privé place
 *   l'échange en tête du menu « Privé ».
 * - Un participant qui change de nom affiché est renommé sur ses messages.
 * - Le nom d'un compte supprimé disparaît de ses messages.
 * - À chaque (re)connexion, les messages récents, les échanges privés et les
 *   épingles sont rechargés pour rattraper ce qui a été manqué, puis les envois en attente repartent.
 */
import { useEffect } from "react";

import { unlockAudioOnGesture } from "@/shared/audio/context";
import { labels } from "@/shared/i18n";
import type { RealtimeClient, RealtimeStatus } from "@/shared/realtime/client";

import { useChatAlerts } from "./alerts";
import { type ChatMessage, parseMessage, parseRemovedAccount, parseRenamedAccount } from "./api";
import { type ConversationKey, conversationOf, peerOf } from "./conversation";
import { usePinsStore } from "./pinsStore";
import { usePrivateThreads } from "./privateThreads";
import { chatStoreOf, knownConversations } from "./store";

const PENDING_RETRY_MS = 5000;

/**
 * Tient à jour l'échange privé d'un message reçu.
 *
 * @returns `false` si le message n'est pas plus récent que l'échange connu :
 * c'est alors la modification d'un ancien message, pas une nouveauté.
 */
function noteThread(message: ChatMessage, peerId: string): boolean {
  const { threads, note } = usePrivateThreads.getState();
  const known = threads.find((thread) => thread.peer.id === peerId);
  const fromPeer = message.author.id === peerId;
  const peer = known?.peer ?? {
    id: peerId,
    name: fromPeer ? message.author.displayName : labels.chat.privateFormer,
    isGm: fromPeer && message.author.role === "gm",
  };
  note({ peer, lastPosition: message.position });
  return known === undefined || message.position > known.lastPosition;
}

/** Range un message reçu et signale sa nouveauté au lecteur. */
function receive(message: ChatMessage, viewerId: string, viewerIsGm: boolean): void {
  const key = conversationOf(message, viewerId);
  const store = chatStoreOf(key).getState();
  const isUnknown = !store.messages.some((known) => known.id === message.id);
  store.upsert(message);
  usePinsStore.getState().noteMessage(message);
  const peer = peerOf(key);
  const isNew = peer === null ? isUnknown : noteThread(message, peer);
  if (isNew && message.deletedBy === null && message.author.id !== viewerId) {
    const ring = message.channel === "gm" && !viewerIsGm;
    useChatAlerts.getState().noteIncoming(key, ring);
  }
}

function forEachChannel(action: (key: ConversationKey) => void): void {
  knownConversations().forEach(action);
}

export function useChatSync(
  realtime: RealtimeClient | null,
  status: RealtimeStatus,
  viewerId: string,
  viewerIsGm: boolean,
): void {
  useEffect(() => {
    if (realtime === null) {
      return;
    }
    // La sonnerie arrive sans geste du joueur : le son doit être réveillé avant.
    unlockAudioOnGesture();
    const unsubscribe = realtime.on("chat.message", (data) => {
      const message = parseMessage(data);
      if (message !== null) {
        receive(message, viewerId, viewerIsGm);
      }
    });
    const unsubscribeRename = realtime.on("account.changed", (data) => {
      const renamed = parseRenamedAccount(data);
      if (renamed !== null) {
        forEachChannel((channel) =>
          chatStoreOf(channel).getState().renameAuthor(renamed.id, renamed.displayName),
        );
      }
    });
    const unsubscribeRemoval = realtime.on("account.removed", (data) => {
      const removedId = parseRemovedAccount(data);
      if (removedId !== null) {
        forEachChannel((channel) => chatStoreOf(channel).getState().forgetAuthor(removedId));
        usePrivateThreads.getState().forget(removedId);
      }
    });
    return () => {
      unsubscribe();
      unsubscribeRename();
      unsubscribeRemoval();
      forEachChannel((channel) => chatStoreOf(channel).getState().reset());
      usePinsStore.getState().reset();
      usePrivateThreads.getState().reset();
      useChatAlerts.getState().reset();
    };
  }, [realtime, viewerId, viewerIsGm]);

  useEffect(() => {
    if (status !== "online") {
      return;
    }
    // Un échec est rattrapé à la prochaine reconnexion ; les messages suivants arrivent par le temps réel.
    forEachChannel((channel) => {
      const chat = chatStoreOf(channel).getState();
      void chat.loadLatest().catch(() => undefined);
      void chat.flushPending();
    });
    void usePinsStore
      .getState()
      .load()
      .catch(() => undefined);
    usePrivateThreads
      .getState()
      .load()
      .catch((error: unknown) => console.warn("Échanges privés non relus", error));
  }, [status]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      forEachChannel((channel) => {
        const chat = chatStoreOf(channel).getState();
        if (chat.pending.some((entry) => entry.errorCode === null)) {
          void chat.flushPending();
        }
      });
    }, PENDING_RETRY_MS);
    return () => window.clearInterval(timer);
  }, []);
}

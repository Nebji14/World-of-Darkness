import { beforeEach, describe, expect, it, vi } from "vitest";

import { useChatAlerts } from "./alerts";
import { type PrivateThread, privateMenu, usePrivateThreads } from "./privateThreads";

const apiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/shared/api/client", async (original) => ({
  ...(await original<typeof import("@/shared/api/client")>()),
  apiRequest,
}));

function contact(id: string) {
  return { id, name: id, isGm: false };
}

function thread(id: string, lastPosition: number): PrivateThread {
  return { peer: contact(id), lastPosition };
}

/** Réponse du serveur, passée par l'analyse du client. */
function serve(...threads: readonly { id: string; position: number; unread: number }[]): void {
  apiRequest.mockImplementation((_path: string, options: { parse?: (data: unknown) => unknown }) =>
    Promise.resolve(
      options.parse?.(
        threads.map(({ id, position, unread }) => ({
          peer_id: id,
          peer_name: id,
          peer_role: "player",
          last_position: position,
          unread,
        })),
      ),
    ),
  );
}

beforeEach(() => {
  apiRequest.mockReset();
  apiRequest.mockResolvedValue(undefined);
  usePrivateThreads.getState().reset();
  useChatAlerts.getState().reset();
});

describe("échanges privés", () => {
  it("retrouve les conversations et les non-lus à la connexion", async () => {
    serve({ id: "tom", position: 9, unread: 2 }, { id: "ana", position: 4, unread: 0 });

    await usePrivateThreads.getState().load();

    expect(usePrivateThreads.getState().threads.map(({ peer }) => peer.id)).toEqual(["tom", "ana"]);
    expect(useChatAlerts.getState().unread["dm:tom"]).toBe(2);
  });

  it("garde un message arrivé pendant la lecture de la liste", async () => {
    serve({ id: "tom", position: 3, unread: 0 });
    usePrivateThreads.getState().note(thread("tom", 5));
    useChatAlerts.getState().noteIncoming("dm:tom", false);

    await usePrivateThreads.getState().load();

    expect(usePrivateThreads.getState().threads[0]?.lastPosition).toBe(5);
    expect(useChatAlerts.getState().unread["dm:tom"]).toBe(1);
  });

  it("remonte en tête la conversation du dernier message", () => {
    const { note } = usePrivateThreads.getState();
    note(thread("ana", 1));
    note(thread("tom", 2));
    note(thread("ana", 3));

    expect(usePrivateThreads.getState().threads).toEqual([thread("ana", 3), thread("tom", 2)]);
  });

  it("enregistre la lecture une seule fois", () => {
    usePrivateThreads.getState().note(thread("tom", 5));
    useChatAlerts.getState().noteIncoming("dm:tom", false);

    usePrivateThreads.getState().markRead("tom");
    usePrivateThreads.getState().markRead("tom");

    expect(useChatAlerts.getState().unread["dm:tom"]).toBe(0);
    expect(apiRequest).toHaveBeenCalledExactlyOnceWith("/api/chat/private/tom/read", {
      method: "PUT",
      body: { position: 5 },
    });
  });
});

describe("privateMenu", () => {
  it("sépare les conversations commencées des autres participants", () => {
    const menu = privateMenu([thread("tom", 5), thread("absent", 2)], [
      contact("ana"),
      { ...contact("tom"), name: "Tom renommé" },
    ]);

    expect(menu.ongoing.map(({ name }) => name)).toEqual(["Tom renommé", "absent"]);
    expect(menu.others.map(({ id }) => id)).toEqual(["ana"]);
  });
});

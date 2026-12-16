import { describe, expect, it } from "vitest";

import { parseCurrentGame } from "./api";

const game = { id: "g1", started_at: "2026-12-16T20:00:00Z", recording_paused: false };

describe("parseCurrentGame", () => {
  it("lit la partie en cours", () => {
    expect(parseCurrentGame({ game })).toEqual({
      id: "g1",
      startedAt: new Date("2026-12-16T20:00:00Z"),
      recordingPaused: false,
    });
  });

  it("distingue l'absence de partie", () => {
    expect(parseCurrentGame({ game: null })).toBeNull();
  });

  it.each([
    null,
    {},
    { game: { ...game, id: 1 } },
    { game: { ...game, started_at: "hier" } },
    { game: { ...game, recording_paused: undefined } },
  ])("rejette %j", (data) => {
    expect(() => parseCurrentGame(data)).toThrow();
  });
});

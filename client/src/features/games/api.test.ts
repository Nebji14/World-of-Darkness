import { describe, expect, it } from "vitest";

import { parseCurrentGame } from "./api";

describe("parseCurrentGame", () => {
  it("lit le début de la partie en cours", () => {
    expect(parseCurrentGame({ started_at: "2026-12-16T20:00:00Z" })).toEqual(
      new Date("2026-12-16T20:00:00Z"),
    );
  });

  it("distingue l'absence de partie", () => {
    expect(parseCurrentGame({ started_at: null })).toBeNull();
  });

  it.each([null, {}, { started_at: 12 }, { started_at: "hier" }])("rejette %j", (data) => {
    expect(() => parseCurrentGame(data)).toThrow();
  });
});

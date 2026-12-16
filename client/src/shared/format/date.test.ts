import { describe, expect, it } from "vitest";

import { since } from "./date";

describe("since", () => {
  const start = new Date(2026, 11, 16, 20, 5);

  it("donne l'heure de début, même passé minuit", () => {
    expect(since(start, new Date(2026, 11, 17, 0, 30))).toBe("20 h 05");
  });

  it("donne le jour au-delà de douze heures", () => {
    expect(since(start, new Date(2026, 11, 18, 9, 0))).toBe("le 16 déc.");
  });
});

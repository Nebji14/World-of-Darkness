import { describe, expect, it } from "vitest";

import { ApiError } from "@/shared/api/client";

import { parseGameDetails, parsePlayedGame } from "./api";
import { pdfName } from "./download";
import { groupGames } from "./folders";
import { parseMarkdown } from "./markdown";

const VISIT = { arrived_at: "2026-12-16T19:00:00Z", left_at: "2026-12-16T20:00:00Z" };
const VALID = {
  id: "3f1c",
  started_at: "2026-12-16T19:00:00Z",
  ended_at: "2026-12-16T22:00:00Z",
  players: 1,
  folder_id: null,
  status: "failed",
  failure: "busy",
  title: "",
  body: "",
  revision: 2,
  participants: [{ name: null, character: null, visits: [VISIT] }],
};

const plain = (text: string) => ({ text, bold: false });

describe("lecture d'une partie", () => {
  it("convertit la réponse du serveur", () => {
    const game = parseGameDetails(VALID);
    expect(game).toMatchObject({ status: "failed", failure: "busy", revision: 2 });
    expect(game.participants[0]?.visits[0]?.leftAt).toEqual(new Date(VISIT.left_at));
  });

  it("accepte une partie sans résumé et refuse un état inconnu", () => {
    expect(parsePlayedGame({ ...VALID, status: null, failure: null }).status).toBeNull();
    expect(() => parsePlayedGame({ ...VALID, status: "autre" })).toThrow(ApiError);
  });
});

describe("texte d'un résumé", () => {
  it("reconnaît titres, listes, paragraphes et gras", () => {
    expect(parseMarkdown("## Scène\n\nIsaac **entre**.\n- Un\n\n- Deux\nFin")).toEqual([
      { kind: "heading", spans: [plain("Scène")] },
      { kind: "paragraph", spans: [plain("Isaac "), { text: "entre", bold: true }, plain(".")] },
      { kind: "list", items: [[plain("Un")], [plain("Deux")]] },
      { kind: "paragraph", spans: [plain("Fin")] },
    ]);
  });

  it("garde une balise HTML comme du texte", () => {
    expect(parseMarkdown("<b>x</b>")).toEqual([{ kind: "paragraph", spans: [plain("<b>x</b>")] }]);
  });
});

describe("rangement par dossier", () => {
  it("montre d'abord les parties à ranger, puis tous les dossiers", () => {
    const game = (id: string, folder_id: string | null) =>
      parsePlayedGame({ ...VALID, id, folder_id });
    const folders = [
      { id: "a", name: "Chapitre 1" },
      { id: "b", name: "Chapitre 2" },
    ];

    const groups = groupGames([game("1", "a"), game("2", null), game("3", "disparu")], folders);

    expect(groups.map((g) => [g.folder?.name ?? null, g.games.map(({ id }) => id)])).toEqual([
      [null, ["2", "3"]],
      ["Chapitre 1", ["1"]],
      ["Chapitre 2", []],
    ]);
  });
});

describe("nom du PDF", () => {
  it("retire les caractères refusés par Windows", () => {
    const startedAt = new Date(2026, 11, 6, 20);
    expect(pdfName({ startedAt, title: "Qui ? : la crypte" })).toBe("2026-12-06 Qui la crypte.pdf");
    expect(pdfName({ startedAt, title: "" })).toBe("2026-12-06 Partie sans titre.pdf");
  });
});

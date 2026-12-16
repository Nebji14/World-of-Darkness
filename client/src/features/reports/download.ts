/** Téléchargement du résumé en PDF. */
import { labels } from "@/shared/i18n";

import type { PlayedGame } from "./api";

/** Nom du fichier : « 2026-12-16 Sous la chapelle.pdf », sans caractère refusé par Windows. */
export function pdfName(game: Pick<PlayedGame, "startedAt" | "title">): string {
  const { startedAt: day } = game;
  const date = [day.getFullYear(), day.getMonth() + 1, day.getDate()]
    .map((part) => String(part).padStart(2, "0"))
    .join("-");
  const title = (game.title || labels.reports.untitled)
    .replace(/[\\/:*?"<>|]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return `${date} ${title}.pdf`;
}

/** Enregistre un fichier dans les téléchargements du navigateur. */
export function downloadFile(content: Blob, name: string): void {
  const url = URL.createObjectURL(content);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  // Libéré après coup : le navigateur lit encore le fichier au moment du clic.
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

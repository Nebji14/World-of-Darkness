/** Mise en forme des dates affichées dans l'interface (français). */

/** Date en toutes lettres : « 17 novembre 2026 ». */
export function longDate(date: Date): string {
  return date.toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

/** Heure : « 20 h 05 ». */
export function clock(moment: Date): string {
  return `${moment.getHours()} h ${String(moment.getMinutes()).padStart(2, "0")}`;
}

const HALF_DAY_MS = 12 * 60 * 60 * 1000;

/**
 * Début d'une période en cours : « 20 h 15 », même passé minuit ; au-delà de
 * douze heures, le jour seul : « le 16 déc. ».
 */
export function since(start: Date, now: Date = new Date()): string {
  if (now.getTime() - start.getTime() < HALF_DAY_MS) {
    return clock(start);
  }
  return `le ${start.toLocaleDateString("fr-FR", { day: "numeric", month: "short" })}`;
}

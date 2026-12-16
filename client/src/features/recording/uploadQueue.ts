/**
 * Envoi des extraits, un par un et en arrière-plan.
 *
 * Une coupure ou une saturation du service ne perd rien : l'extrait est renvoyé
 * plus tard avec le même numéro, et le serveur ne l'enregistre qu'une fois.
 */
import { ApiError } from "@/shared/api/client";

/** Jusqu'à quarante minutes de parole ; au-delà, les plus anciens sont abandonnés. */
const MAX_PENDING = 20;
export const RETRY_MS = 15_000;

/** Un renvoi ne sert que si la cause peut disparaître d'elle-même. */
function isTemporary(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    error.code !== "transcription_not_configured" &&
    (error.status === 0 || error.status === 429 || error.status >= 500)
  );
}

export class UploadQueue<T> {
  private readonly pending: T[] = [];
  private sending = false;

  /**
   * @param send envoie un extrait.
   * @param onResult reçoit `null` après un envoi réussi, sinon l'erreur.
   */
  constructor(
    private readonly send: (item: T) => Promise<void>,
    private readonly onResult: (error: unknown) => void,
  ) {}

  add(item: T): void {
    this.pending.push(item);
    if (this.pending.length > MAX_PENDING) {
      // Le premier est peut-être en cours d'envoi.
      this.pending.splice(this.sending ? 1 : 0, 1);
      console.warn("Extrait abandonné : trop d'envois en attente");
    }
    void this.run();
  }

  private async run(): Promise<void> {
    if (this.sending) {
      return;
    }
    this.sending = true;
    for (let item = this.pending[0]; item !== undefined; item = this.pending[0]) {
      try {
        await this.send(item);
        this.pending.shift();
        this.onResult(null);
      } catch (error) {
        this.onResult(error);
        if (isTemporary(error)) {
          await new Promise((resolve) => setTimeout(resolve, RETRY_MS));
        } else {
          console.warn("Extrait refusé", error);
          this.pending.shift();
        }
      }
    }
    this.sending = false;
  }
}

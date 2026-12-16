/** Appels API de l'historique des parties, réservé au MJ. */
import { ApiError, apiRequest, fetchBlob, isRecord } from "@/shared/api/client";

const PATH = "/api/game-reports";
const STATUSES = ["writing", "ready", "empty", "failed"] as const;
const FAILURES = ["not_configured", "busy", "unavailable"] as const;

export type ReportStatus = (typeof STATUSES)[number];
export type ReportFailure = (typeof FAILURES)[number];

export interface PlayedGame {
  readonly id: string;
  readonly startedAt: Date;
  readonly endedAt: Date;
  readonly players: number;
  /** Dossier où la partie est rangée. */
  readonly folderId: string | null;
  /** `null` si aucun résumé n'a été demandé. */
  readonly status: ReportStatus | null;
  readonly failure: ReportFailure | null;
  readonly title: string;
}

export interface Visit {
  readonly arrivedAt: Date;
  readonly leftAt: Date;
}

export interface Participant {
  /** `null` si le compte a été supprimé. */
  readonly name: string | null;
  readonly character: string | null;
  readonly visits: readonly Visit[];
}

export interface GameDetails extends PlayedGame {
  readonly body: string;
  /** Change à chaque modification du texte ; à renvoyer avec une correction. */
  readonly revision: number;
  readonly participants: readonly Participant[];
}

function invalid(): ApiError {
  return new ApiError(502, "internal_error");
}

function toDate(value: unknown): Date {
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) {
    throw invalid();
  }
  return new Date(value);
}

function optionalText(value: unknown): string | null {
  if (value !== null && typeof value !== "string") {
    throw invalid();
  }
  return value;
}

function oneOf<T extends string>(values: readonly T[], value: unknown): T | null {
  const found = values.find((candidate) => candidate === value);
  if (found === undefined && value !== null) {
    throw invalid();
  }
  return found ?? null;
}

export function parsePlayedGame(data: unknown): PlayedGame {
  if (
    !isRecord(data) ||
    typeof data.id !== "string" ||
    typeof data.players !== "number" ||
    typeof data.title !== "string"
  ) {
    throw invalid();
  }
  return {
    id: data.id,
    startedAt: toDate(data.started_at),
    endedAt: toDate(data.ended_at),
    players: data.players,
    folderId: optionalText(data.folder_id),
    status: oneOf(STATUSES, data.status),
    failure: oneOf(FAILURES, data.failure),
    title: data.title,
  };
}

function parseVisit(data: unknown): Visit {
  if (!isRecord(data)) {
    throw invalid();
  }
  return { arrivedAt: toDate(data.arrived_at), leftAt: toDate(data.left_at) };
}

function parseParticipant(data: unknown): Participant {
  if (!isRecord(data) || !Array.isArray(data.visits)) {
    throw invalid();
  }
  return {
    name: optionalText(data.name),
    character: optionalText(data.character),
    visits: data.visits.map(parseVisit),
  };
}

export function parseGameDetails(data: unknown): GameDetails {
  if (
    !isRecord(data) ||
    typeof data.body !== "string" ||
    typeof data.revision !== "number" ||
    !Array.isArray(data.participants)
  ) {
    throw invalid();
  }
  return {
    ...parsePlayedGame(data),
    body: data.body,
    revision: data.revision,
    participants: data.participants.map(parseParticipant),
  };
}

export function fetchPlayedGames(): Promise<readonly PlayedGame[]> {
  return apiRequest(PATH, {
    parse: (data) => {
      if (!Array.isArray(data)) {
        throw invalid();
      }
      return data.map(parsePlayedGame);
    },
  });
}

export function fetchGameDetails(gameId: string): Promise<GameDetails> {
  return apiRequest(`${PATH}/${gameId}`, { parse: parseGameDetails });
}

/** Enregistre la correction du MJ ; refusée si le texte a changé depuis `revision`. */
export function saveReport(
  gameId: string,
  title: string,
  body: string,
  revision: number,
): Promise<void> {
  return apiRequest(`${PATH}/${gameId}`, { method: "PUT", body: { title, body, revision } });
}

/** Demande un nouveau résumé ; il est rédigé en arrière-plan. */
export function requestReport(gameId: string): Promise<void> {
  return apiRequest(`${PATH}/${gameId}/summary`, { method: "POST" });
}

/** Supprime une partie, ses paroles et son résumé. */
export function deletePlayedGame(gameId: string): Promise<void> {
  return apiRequest(`${PATH}/${gameId}`, { method: "DELETE" });
}

export function fetchReportPdf(gameId: string): Promise<Blob> {
  return fetchBlob(`${PATH}/${gameId}/pdf`);
}

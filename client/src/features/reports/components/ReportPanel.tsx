"use client";

/**
 * Partie choisie : horaires, joueurs présents et résumé, que le MJ peut
 * corriger, refaire, télécharger ou supprimer.
 */
import { useState } from "react";

import { clock, longDate } from "@/shared/format/date";
import { fill, labels } from "@/shared/i18n";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";

import {
  deletePlayedGame,
  fetchReportPdf,
  type GameDetails,
  requestReport,
  saveReport,
} from "../api";
import { downloadFile, pdfName } from "../download";
import { fileGame, type GameFolder } from "../folders";
import { Attendance } from "./Attendance";
import { FolderSelect } from "./FolderSelect";
import { ReportBody } from "./ReportBody";
import { ReportButton } from "./ReportButton";
import { ReportEditor } from "./ReportEditor";

const PANEL =
  "border-line bg-panel flex min-h-0 flex-col gap-4 overflow-y-auto rounded-xs border px-8 py-6";

interface ReportPanelProps {
  readonly game: GameDetails;
  readonly folders: readonly GameFolder[];
  readonly busy: boolean;
  readonly run: (action: () => Promise<void>) => Promise<boolean>;
}

type Question = "rewrite" | "delete" | null;

export function ReportPanel({ game, folders, busy, run }: ReportPanelProps) {
  const text = labels.reports;
  const [editing, setEditing] = useState(false);
  const [question, setQuestion] = useState<Question>(null);
  const title = game.title || text.untitled;
  const writing = game.status === "writing";
  const readable = game.body !== "" && !writing;
  const notice = statusNotice(game);
  const deleting = question === "delete";

  async function save(newTitle: string, body: string, revision: number): Promise<void> {
    if (await run(() => saveReport(game.id, newTitle, body, revision))) {
      setEditing(false);
    }
  }

  function confirm(): void {
    const action = deleting ? deletePlayedGame : requestReport;
    setQuestion(null);
    void run(() => action(game.id));
  }

  if (editing) {
    return (
      <section aria-label={title} className={PANEL}>
        <ReportEditor
          game={game}
          busy={busy}
          onSave={(...change) => void save(...change)}
          onCancel={() => setEditing(false)}
        />
      </section>
    );
  }

  return (
    <section aria-label={title} className={PANEL}>
      <header className="flex flex-col gap-3">
        <div>
          <h2 className="font-display text-ink-bright text-[22px] font-bold tracking-[1px]">
            {title}
          </h2>
          <p className="text-ink-muted text-lg italic">
            {fill(text.schedule, {
              date: longDate(game.startedAt),
              start: clock(game.startedAt),
              end: clock(game.endedAt),
            })}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {readable && (
            <>
              <ReportButton
                tone="main"
                disabled={busy}
                onClick={() =>
                  void run(async () => downloadFile(await fetchReportPdf(game.id), pdfName(game)))
                }
              >
                {text.pdf}
              </ReportButton>
              <ReportButton disabled={busy} onClick={() => setEditing(true)}>
                {text.edit}
              </ReportButton>
            </>
          )}
          {!writing && (
            <ReportButton
              disabled={busy}
              onClick={() =>
                readable ? setQuestion("rewrite") : void run(() => requestReport(game.id))
              }
            >
              {readable ? text.rewrite : text.write}
            </ReportButton>
          )}
          <ReportButton tone="danger" disabled={busy} onClick={() => setQuestion("delete")}>
            {text.remove}
          </ReportButton>
        </div>
        <FolderSelect
          folders={folders}
          value={game.folderId}
          disabled={busy}
          onChange={(folderId) => void run(() => fileGame(game.id, folderId))}
        />
      </header>
      <Attendance participants={game.participants} />
      {notice !== null && (
        <p
          role="status"
          className={`text-lg italic ${
            game.status === "failed" ? "text-danger-bright" : "text-ink-muted"
          }`}
        >
          {notice}
        </p>
      )}
      {readable && <ReportBody source={game.body} />}
      <ConfirmDialog
        open={question !== null}
        title={deleting ? text.deleteTitle : text.rewriteTitle}
        question={deleting ? text.deleteQuestion : text.rewriteQuestion}
        confirmLabel={deleting ? text.remove : text.rewriteConfirm}
        cancelLabel={text.cancel}
        onConfirm={confirm}
        onCancel={() => setQuestion(null)}
      />
    </section>
  );
}

/** Message affiché à la place du résumé, ou au-dessus du texte précédent. */
function statusNotice(game: GameDetails): string | null {
  const text = labels.reports;
  if (game.status === "ready") {
    return null;
  }
  if (game.status === "failed") {
    return text.failure[game.failure ?? "unavailable"];
  }
  return text.status[game.status ?? "none"];
}

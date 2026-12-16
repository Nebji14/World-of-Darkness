"use client";

/**
 * Fenêtre des parties jouées : liste à gauche, résumé de la partie choisie à
 * droite. Le serveur refuse l'historique à tout autre compte que le MJ.
 */
import { useEffect } from "react";

import { errorLabel, labels } from "@/shared/i18n";
import { DetachedTitleBar } from "@/shared/ui/DetachedTitleBar";

import { useReportsTool } from "../useReportsTool";
import { GameList } from "./GameList";
import { ReportPanel } from "./ReportPanel";

const MESSAGE = "text-ink-muted flex flex-1 items-center justify-center p-8 text-xl italic";

export function ReportsToolScreen() {
  const { games, folders, selectedId, details, errorCode, busy, select, run } = useReportsTool();
  const text = labels.reports;

  useEffect(() => {
    document.title = text.windowTitle;
  }, [text.windowTitle]);

  return (
    <div className="bg-night text-ink flex h-screen flex-col">
      <DetachedTitleBar title={text.windowTitle} subtitle={text.subtitle} closeLabel={text.close} />
      {errorCode !== null && (
        <p
          role="alert"
          className="border-blood-line bg-danger-panel text-danger-bright shrink-0 border-b px-8 py-2 text-[15px]"
        >
          {errorLabel(errorCode)}
        </p>
      )}
      {games === null ? (
        <main className={MESSAGE}>{text.loading}</main>
      ) : (
        <main className="grid min-h-0 flex-1 grid-cols-[340px_minmax(0,1fr)] gap-6 p-8">
          <GameList
            games={games}
            folders={folders}
            selectedId={selectedId}
            busy={busy}
            onSelect={select}
            run={run}
          />
          {details === null ? (
            <p className={MESSAGE}>{selectedId === null ? text.selectHint : text.loading}</p>
          ) : (
            <ReportPanel key={details.id} game={details} folders={folders} busy={busy} run={run} />
          )}
        </main>
      )}
    </div>
  );
}

"use client";

/**
 * Correction d'un résumé par le MJ. Le texte saisi reste en place si
 * l'enregistrement échoue, et n'est jamais remplacé par une mise à jour reçue
 * pendant la saisie.
 */
import { useId, useState } from "react";

import { labels } from "@/shared/i18n";

import type { GameDetails } from "../api";
import { ReportButton } from "./ReportButton";

const MAX_TITLE_LENGTH = 120;
const MAX_BODY_LENGTH = 40_000;
const FIELD =
  "border-line-strong bg-field text-ink focus:border-gold w-full rounded-xs border px-3 py-2";
const LABEL = "text-ink-muted text-sm italic";

interface ReportEditorProps {
  readonly game: GameDetails;
  readonly busy: boolean;
  readonly onSave: (title: string, body: string, revision: number) => void;
  readonly onCancel: () => void;
}

export function ReportEditor({ game, busy, onSave, onCancel }: ReportEditorProps) {
  const text = labels.reports;
  const [title, setTitle] = useState(game.title);
  const [body, setBody] = useState(game.body);
  const [revision] = useState(game.revision);
  const hintId = useId();
  const complete = title.trim() !== "" && body.trim() !== "";

  return (
    <form
      className="flex min-h-0 flex-1 flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(title, body, revision);
      }}
    >
      <label className="flex flex-col gap-1">
        <span className={LABEL}>{text.titleField}</span>
        <input
          value={title}
          maxLength={MAX_TITLE_LENGTH}
          onChange={(event) => setTitle(event.target.value)}
          className={`${FIELD} text-xl font-bold`}
        />
      </label>
      <label className="flex min-h-0 flex-1 flex-col gap-1">
        <span className={LABEL}>{text.bodyField}</span>
        <textarea
          value={body}
          maxLength={MAX_BODY_LENGTH}
          aria-describedby={hintId}
          onChange={(event) => setBody(event.target.value)}
          className={`${FIELD} min-h-[200px] flex-1 resize-none text-[18px] leading-[1.5]`}
        />
      </label>
      <p id={hintId} className={LABEL}>
        {text.bodyHint}
      </p>
      <div className="flex justify-end gap-3">
        <ReportButton onClick={onCancel} disabled={busy}>
          {text.cancel}
        </ReportButton>
        <ReportButton type="submit" tone="main" disabled={busy || !complete}>
          {text.save}
        </ReportButton>
      </div>
    </form>
  );
}

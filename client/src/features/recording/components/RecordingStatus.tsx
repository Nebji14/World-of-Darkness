/**
 * Voyant d'enregistrement, visible de chacun pendant la partie : il dit si sa
 * voix est enregistrée, et permet d'autoriser le micro après un refus.
 */
import { labels } from "@/shared/i18n";

import type { Recording } from "../useRecording";

interface RecordingStatusProps {
  readonly recording: Recording;
  readonly className: string;
}

export function RecordingStatus({ recording, className }: RecordingStatusProps) {
  const text = labels.recording;
  const { state, failing } = recording;
  if (state === "off") {
    return null;
  }
  const live = state === "on" && !failing;

  return (
    <div
      className={`bg-panel/95 flex items-center gap-2.5 rounded-sm border px-3 py-1.5 ${
        state === "blocked" || failing ? "border-danger" : "border-line"
      } ${className}`}
    >
      <span
        aria-hidden="true"
        className={`size-2.5 shrink-0 rounded-full ${
          live ? "bg-danger animate-pulse motion-reduce:animate-none" : "bg-ink-faint"
        }`}
      />
      <p role="status" className="text-ink text-[16px] leading-5">
        {failing && state === "on" ? text.failing : text[state]}
      </p>
      {state === "blocked" && (
        <button
          type="button"
          onClick={recording.retry}
          className="border-line-strong font-display text-ink hover:border-gold shrink-0 cursor-pointer rounded-xs border px-2.5 py-1 text-[10px] font-bold tracking-[1.5px]"
        >
          {text.retry}
        </button>
      )}
    </div>
  );
}

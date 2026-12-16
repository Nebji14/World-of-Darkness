/** Choix du dossier où une partie est rangée. */
import { labels } from "@/shared/i18n";

import type { GameFolder } from "../folders";

interface FolderSelectProps {
  readonly folders: readonly GameFolder[];
  readonly value: string | null;
  readonly disabled: boolean;
  readonly onChange: (folderId: string | null) => void;
}

export function FolderSelect({ folders, value, disabled, onChange }: FolderSelectProps) {
  const text = labels.reports;
  if (folders.length === 0) {
    return null;
  }
  return (
    <label className="text-ink-muted flex items-center gap-2 text-base italic">
      {text.folder}
      <select
        value={value ?? ""}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value === "" ? null : event.target.value)}
        className="border-line-strong bg-field text-ink h-[34px] max-w-[260px] cursor-pointer rounded-xs border px-2 not-italic"
      >
        <option value="">{text.noFolder}</option>
        {folders.map((folder) => (
          <option key={folder.id} value={folder.id}>
            {folder.name}
          </option>
        ))}
      </select>
    </label>
  );
}

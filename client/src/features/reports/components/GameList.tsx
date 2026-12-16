"use client";

/**
 * Parties jouées, rangées par dossier. Le MJ crée, renomme et supprime ses
 * dossiers ici ; supprimer un dossier laisse ses parties dans la liste.
 */
import { useState } from "react";

import { labels } from "@/shared/i18n";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";
import { InlineName } from "@/shared/ui/InlineName";

import type { PlayedGame } from "../api";
import {
  createFolder,
  deleteFolder,
  FOLDER_NAME_MAX,
  type GameFolder,
  groupGames,
  renameFolder,
} from "../folders";
import { GameRow } from "./GameRow";

const SMALL_BUTTON =
  "text-ink-muted hover:text-ink cursor-pointer px-1 text-sm disabled:cursor-wait disabled:opacity-50";
const NEW_FOLDER = "new";

interface GameListProps {
  readonly games: readonly PlayedGame[];
  readonly folders: readonly GameFolder[];
  readonly selectedId: string | null;
  readonly busy: boolean;
  readonly onSelect: (gameId: string) => void;
  readonly run: (action: () => Promise<void>) => Promise<boolean>;
}

export function GameList({ games, folders, selectedId, busy, onSelect, run }: GameListProps) {
  const text = labels.reports;
  const [naming, setNaming] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<GameFolder | null>(null);

  const nameField = (initial: string, submit: (name: string) => Promise<void>) => (
    <InlineName
      initial={initial}
      label={text.folderName}
      maxLength={FOLDER_NAME_MAX}
      onSubmit={(name) => {
        setNaming(null);
        void run(() => submit(name));
      }}
      onCancel={() => setNaming(null)}
      className="h-7 min-w-0 flex-1 text-base"
    />
  );

  return (
    <section
      aria-label={text.listTitle}
      className="border-line bg-panel flex min-h-0 flex-col rounded-xs border px-4 py-5"
    >
      <div className="mb-3 flex items-baseline justify-between px-1">
        <h2 className="font-display text-gold text-[12px] font-bold tracking-[3px]">
          {text.listTitle}
        </h2>
        <button
          type="button"
          disabled={busy}
          onClick={() => setNaming(NEW_FOLDER)}
          className={SMALL_BUTTON}
        >
          {text.newFolder}
        </button>
      </div>
      {naming === NEW_FOLDER && <div className="mb-3 flex px-1">{nameField("", createFolder)}</div>}
      {games.length === 0 && <p className="text-ink-faint px-1 text-lg italic">{text.none}</p>}
      <div className="flex min-h-0 flex-col gap-4 overflow-y-auto">
        {groupGames(games, folders).map(({ folder, games: filed }) => (
          <section key={folder?.id ?? "loose"} aria-label={folder?.name ?? text.noFolder}>
            {folder !== null && (
              <div className="border-line-soft mb-2 flex items-center gap-1 border-b px-1 pb-1">
                {naming === folder.id ? (
                  nameField(folder.name, (name) => renameFolder(folder.id, name))
                ) : (
                  <>
                    <h3 className="text-copper-light min-w-0 flex-1 truncate text-lg font-bold">
                      {folder.name}
                    </h3>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setNaming(folder.id)}
                      className={SMALL_BUTTON}
                    >
                      {text.renameFolder}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={`${text.deleteFolder} ${folder.name}`}
                      title={text.deleteFolder}
                      onClick={() => setDeleting(folder)}
                      className={SMALL_BUTTON}
                    >
                      ✕
                    </button>
                  </>
                )}
              </div>
            )}
            {folder === null && folders.length > 0 && (
              <h3 className="text-ink-muted mb-2 px-1 text-base italic">{text.noFolder}</h3>
            )}
            {filed.length === 0 && (
              <p className="text-ink-faint px-1 text-sm italic">{text.emptyFolder}</p>
            )}
            <ul className="flex flex-col gap-2">
              {filed.map((game) => (
                <li key={game.id}>
                  <GameRow
                    game={game}
                    selected={game.id === selectedId}
                    onSelect={() => onSelect(game.id)}
                  />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      <ConfirmDialog
        open={deleting !== null}
        title={text.deleteFolderTitle}
        question={text.deleteFolderQuestion}
        confirmLabel={text.remove}
        cancelLabel={text.cancel}
        onConfirm={() => {
          const target = deleting;
          setDeleting(null);
          if (target !== null) {
            void run(() => deleteFolder(target.id));
          }
        }}
        onCancel={() => setDeleting(null)}
      />
    </section>
  );
}

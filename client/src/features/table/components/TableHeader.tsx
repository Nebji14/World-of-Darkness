/**
 * En-tête de la table : logo, statut de la partie, déconnexion et profil.
 * Côté MJ, le statut passe à gauche, ses outils prennent le centre et le bouton
 * de la partie les suit.
 */
import type { Account } from "@/features/auth/api";
import type { CurrentGame } from "@/features/games/api";
import { GameControl } from "@/features/games/components/GameControl";
import { GameStatus } from "@/features/games/components/GameStatus";
import { RecordingPause } from "@/features/recording/components/RecordingPause";
import { labels } from "@/shared/i18n";
import { openProfile } from "@/shared/windows/detached";

import { initials } from "../seatLayout";
import { GmTools } from "./GmTools";

interface TableHeaderProps {
  readonly account: Account;
  readonly game: CurrentGame | null | undefined;
  readonly loggingOut: boolean;
  readonly onLogout: () => void;
}

export function TableHeader({ account, game, loggingOut, onLogout }: TableHeaderProps) {
  const isGm = account.role === "gm";

  return (
    <header className="border-line-soft absolute inset-x-0 top-0 z-20 h-16 border-b bg-[rgb(11_8_7/0.95)]">
      <p className="font-display text-ink-bright absolute top-3.5 left-8 text-[26px] leading-[35px] font-black tracking-[5px] [text-shadow:0_0_12px_rgb(255_90_20/0.6)]">
        {labels.app.game}
      </p>
      <p className="font-display text-gold absolute top-6 left-[196px] text-xs leading-4 font-bold tracking-[5px]">
        {labels.app.campaign}
      </p>

      <GameStatus game={game} className={isGm ? "left-[340px]" : "left-1/2 -translate-x-1/2"} />
      {/* Un seul bloc : la scène s'élargit avec la fenêtre, et rien ne doit se chevaucher. */}
      {isGm && (
        <div className="absolute top-0 left-[calc(50%-104px)] flex h-16 items-center">
          <GmTools />
          <GameControl game={game} className="relative ml-7" />
          {game && <RecordingPause paused={game.recordingPaused} className="relative ml-3" />}
        </div>
      )}

      <button
        type="button"
        onClick={onLogout}
        disabled={loggingOut}
        className="border-line bg-panel font-display text-ink hover:border-gold absolute top-[15px] right-[77px] h-[34px] cursor-pointer rounded-xs border px-4 text-[11px] font-bold tracking-[2px] transition-colors disabled:cursor-wait disabled:opacity-60"
      >
        {labels.table.logout}
      </button>
      <button
        type="button"
        onClick={openProfile}
        aria-label={`${labels.table.profile} : ${account.displayName}`}
        title={labels.table.profile}
        className={`bg-field font-display absolute top-[13px] right-[26px] flex size-[38px] cursor-pointer items-center justify-center rounded-full border-[1.5px] font-bold transition hover:brightness-125 ${
          isGm ? "border-copper text-[12px] text-[#ca8f68]" : "border-gold text-gold text-[15px]"
        }`}
      >
        {isGm ? labels.table.gm.initials : initials(account.displayName).slice(0, 1)}
      </button>
    </header>
  );
}

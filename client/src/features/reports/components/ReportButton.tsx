/** Bouton de l'historique : ordinaire, principal ou suppression. */
import type { ReactNode } from "react";

const TONES = {
  plain: "border-line-strong text-ink hover:border-gold",
  main: "from-blood-from to-blood-to border-blood-line text-ink-bright bg-linear-to-b hover:brightness-110",
  danger: "border-line-strong text-danger hover:border-danger",
} as const;

interface ReportButtonProps {
  readonly children: ReactNode;
  readonly type?: "button" | "submit";
  readonly tone?: keyof typeof TONES;
  readonly disabled?: boolean;
  readonly onClick?: () => void;
}

export function ReportButton({
  children,
  type = "button",
  tone = "plain",
  disabled = false,
  onClick,
}: ReportButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled}
      onClick={onClick}
      className={`font-display h-[34px] cursor-pointer rounded-xs border px-3.5 text-[11px] font-bold tracking-[2px] transition disabled:cursor-not-allowed disabled:opacity-50 ${TONES[tone]}`}
    >
      {children}
    </button>
  );
}

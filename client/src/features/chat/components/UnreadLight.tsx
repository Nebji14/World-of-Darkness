/**
 * Voyant des messages non lus, avec leur nombre pour les lecteurs d'écran :
 * rouge pour la table et la rubrique du MJ, turquoise pour les échanges privés.
 */
import { labels } from "@/shared/i18n";

interface UnreadLightProps {
  readonly count: number;
  readonly isPrivate?: boolean;
}

export function UnreadLight({ count, isPrivate = false }: UnreadLightProps) {
  const label = count === 1 ? labels.chat.unreadOne : `${count} ${labels.chat.unreadMany}`;
  return (
    <span role="status" aria-label={label} title={label} className="flex items-center">
      <span
        className={`animate-unread-glow block size-2 rounded-full bg-current ${isPrivate ? "text-private" : "text-danger"}`}
      />
    </span>
  );
}

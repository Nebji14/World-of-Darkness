/** Libellés des parties. */
export const frGames = {
  games: {
    none: "AUCUNE PARTIE EN COURS",
    running: "EN PARTIE DEPUIS {time}",
    start: "DÉMARRER LA PARTIE",
    end: "ARRÊTER LA PARTIE",
    failed: "Action non enregistrée. Réessayez.",
    endTitle: "ARRÊTER LA PARTIE",
    endQuestion:
      "La partie se termine pour toute la table. Son heure de fin et la présence des joueurs sont enregistrées.",
    endConfirm: "ARRÊTER",
    endCancel: "CONTINUER",
    endedTitle: "PARTIE TERMINÉE",
    endedMessage:
      "Les micros sont éteints. Le résumé se rédige et sera gardé dans l'outil Parties : tu pourras le corriger, le ranger et le télécharger en PDF.",
    endedOpen: "OUVRIR LES PARTIES",
    endedLater: "PLUS TARD",
  },
} as const;

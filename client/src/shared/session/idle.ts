"use client";

/**
 * Déconnexion après une longue inactivité.
 *
 * Une table laissée ouverte renouvelle sa session toute seule : sans ce
 * contrôle, elle resterait connectée indéfiniment. La dernière activité est
 * partagée entre les fenêtres du navigateur, pour qu'un joueur qui travaille
 * dans sa fiche ne soit pas déconnecté de la table.
 */
import { useEffect, useRef } from "react";

/** Même durée que la session du serveur, onglet fermé. */
export const IDLE_LIMIT_MS = 2 * 60 * 60 * 1000;

const STORAGE_KEY = "hunter:last-activity";
const CHECK_INTERVAL_MS = 30_000;
/** Un mouvement de souris émet des dizaines d'événements : une note suffit. */
const NOTE_INTERVAL_MS = 10_000;
const ACTIVITY_EVENTS = ["pointerdown", "pointermove", "keydown", "wheel"] as const;

function lastActivity(): number {
  return Number(window.localStorage.getItem(STORAGE_KEY) ?? 0);
}

function isIdle(): boolean {
  return Date.now() - lastActivity() >= IDLE_LIMIT_MS;
}

function noteActivity(): void {
  window.localStorage.setItem(STORAGE_KEY, String(Date.now()));
}

/** Note l'activité dans cette fenêtre, tant que le délai n'est pas dépassé. */
export function useActivityTracking(): void {
  useEffect(() => {
    noteActivity();
    function onActivity(): void {
      // Au réveil de l'ordinateur, le premier geste ne doit pas annuler la déconnexion.
      if (!isIdle() && Date.now() - lastActivity() >= NOTE_INTERVAL_MS) {
        noteActivity();
      }
    }
    ACTIVITY_EVENTS.forEach((type) => window.addEventListener(type, onActivity, { passive: true }));
    return () => ACTIVITY_EVENTS.forEach((type) => window.removeEventListener(type, onActivity));
  }, []);
}

/**
 * Appelle `onIdle` une fois le délai d'inactivité dépassé, toutes fenêtres
 * confondues. Le contrôle a aussi lieu au retour sur l'onglet, dont les
 * minuteries ont pu être suspendues.
 *
 * @param suspended - aucune déconnexion tant qu'il vaut `true` ; le délai
 *   repart ensuite de zéro.
 */
export function useIdleLogout(onIdle: () => void, suspended = false): void {
  const onIdleRef = useRef(onIdle);
  useEffect(() => {
    onIdleRef.current = onIdle;
  }, [onIdle]);

  useActivityTracking();

  useEffect(() => {
    function check(): void {
      if (suspended) {
        noteActivity();
      } else if (isIdle()) {
        onIdleRef.current();
      }
    }
    if (suspended) {
      noteActivity();
    }
    const timer = window.setInterval(check, CHECK_INTERVAL_MS);
    document.addEventListener("visibilitychange", check);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [suspended]);
}

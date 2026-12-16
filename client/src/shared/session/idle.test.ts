import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { IDLE_LIMIT_MS, useActivityTracking, useIdleLogout } from "./idle";

const MINUTE = 60_000;

function wait(ms: number): void {
  act(() => vi.advanceTimersByTime(ms));
}

beforeEach(() => {
  vi.useFakeTimers();
  window.localStorage.clear();
});

afterEach(() => vi.useRealTimers());

describe("useIdleLogout", () => {
  it("déconnecte une fois le délai dépassé sans activité", () => {
    const onIdle = vi.fn();
    const { unmount } = renderHook(() => useIdleLogout(onIdle));

    wait(IDLE_LIMIT_MS - MINUTE);
    expect(onIdle).not.toHaveBeenCalled();
    wait(MINUTE);
    expect(onIdle).toHaveBeenCalled();
    unmount();
  });

  it("repart de zéro à chaque activité", () => {
    const onIdle = vi.fn();
    const { unmount } = renderHook(() => useIdleLogout(onIdle));

    wait(IDLE_LIMIT_MS - MINUTE);
    window.dispatchEvent(new Event("keydown"));
    wait(IDLE_LIMIT_MS - MINUTE);

    expect(onIdle).not.toHaveBeenCalled();
    unmount();
  });

  it("tient compte de l'activité d'une autre fenêtre", () => {
    const onIdle = vi.fn();
    const table = renderHook(() => useIdleLogout(onIdle));
    wait(IDLE_LIMIT_MS - MINUTE);
    const sheet = renderHook(() => useActivityTracking());

    wait(IDLE_LIMIT_MS - MINUTE);

    expect(onIdle).not.toHaveBeenCalled();
    table.unmount();
    sheet.unmount();
  });

  it("ne déconnecte pas pendant une suspension, puis repart de zéro", () => {
    const onIdle = vi.fn();
    const { rerender, unmount } = renderHook(({ suspended }) => useIdleLogout(onIdle, suspended), {
      initialProps: { suspended: true },
    });

    wait(2 * IDLE_LIMIT_MS);
    rerender({ suspended: false });
    wait(IDLE_LIMIT_MS - MINUTE);
    expect(onIdle).not.toHaveBeenCalled();

    wait(MINUTE);
    expect(onIdle).toHaveBeenCalled();
    unmount();
  });

  it("n'annule pas la déconnexion au premier geste après une longue veille", () => {
    const onIdle = vi.fn();
    const { unmount } = renderHook(() => useIdleLogout(onIdle));

    // La veille de l'ordinateur fait avancer l'heure sans exécuter les minuteries.
    vi.setSystemTime(Date.now() + IDLE_LIMIT_MS + MINUTE);
    window.dispatchEvent(new Event("pointermove"));
    document.dispatchEvent(new Event("visibilitychange"));

    expect(onIdle).toHaveBeenCalledOnce();
    unmount();
  });
});

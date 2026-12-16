import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/client";

import { RETRY_MS, UploadQueue } from "./uploadQueue";

beforeEach(() => {
  vi.useFakeTimers();
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("UploadQueue", () => {
  it("renvoie un extrait après une coupure, dans l'ordre", async () => {
    const send = vi
      .fn<(item: string) => Promise<void>>()
      .mockRejectedValueOnce(new ApiError(0, "network_error"))
      .mockResolvedValue(undefined);
    const queue = new UploadQueue(send, vi.fn());

    queue.add("a");
    queue.add("b");
    await vi.advanceTimersByTimeAsync(RETRY_MS);

    expect(send.mock.calls.map(([item]) => item)).toEqual(["a", "a", "b"]);
  });

  it.each([
    new ApiError(422, "validation_error"),
    new ApiError(503, "transcription_not_configured"),
  ])("n'insiste pas après un refus définitif ($code)", async (error) => {
    const send = vi
      .fn<(item: string) => Promise<void>>()
      .mockRejectedValueOnce(error)
      .mockResolvedValue(undefined);
    const onResult = vi.fn();
    const queue = new UploadQueue(send, onResult);

    queue.add("a");
    queue.add("b");
    await vi.advanceTimersByTimeAsync(0);

    expect(send.mock.calls.map(([item]) => item)).toEqual(["a", "b"]);
    expect(onResult.mock.calls).toEqual([[error], [null]]);
  });
});

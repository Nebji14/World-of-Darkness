// @vitest-environment node
import { describe, expect, it } from "vitest";

import { encodeWave } from "./wave";

describe("encodeWave", () => {
  it("écrit l'en-tête puis les échantillons bornés", async () => {
    const blob = encodeWave([new Float32Array([0, 1]), new Float32Array([-2])]);
    const buffer = await new Response(blob).arrayBuffer();
    const view = new DataView(buffer);

    expect(buffer.byteLength).toBe(50);
    expect(new TextDecoder().decode(buffer.slice(0, 4))).toBe("RIFF");
    expect(view.getUint32(24, true)).toBe(16_000);
    expect([44, 46, 48].map((at) => view.getInt16(at, true))).toEqual([0, 32_767, -32_767]);
  });
});

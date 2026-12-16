import { beforeEach, describe, expect, it } from "vitest";

import { BLOCK_MS, type Clip, SpeechClips } from "./speechClips";

let clips: Clip[];
let recorder: SpeechClips;
let now: number;

function hear(amplitude: number, ms: number): void {
  for (let elapsed = 0; elapsed < ms; elapsed += BLOCK_MS) {
    recorder.push(new Float32Array(1600).fill(amplitude), now);
    now += BLOCK_MS;
  }
}
const speak = (ms: number): void => hear(0.1, ms);
const silence = (ms: number): void => hear(0.001, ms);

beforeEach(() => {
  clips = [];
  recorder = new SpeechClips((clip) => clips.push(clip));
  now = 0;
});

describe("SpeechClips", () => {
  it("n'envoie rien tant que personne ne parle", () => {
    silence(120_000);
    recorder.flush();

    expect(clips).toEqual([]);
  });

  it("réunit deux répliques, sans le silence, avec l'heure de chacune", () => {
    silence(1_000);
    speak(2_000);
    silence(10_000);
    speak(1_000);
    expect(clips).toEqual([]);
    silence(290_000);

    expect(clips).toHaveLength(1);
    expect(clips[0]?.pieces).toEqual([
      { offsetMs: 0, spokenAt: 700 },
      { offsetMs: 3_000, spokenAt: 12_700 },
    ]);
    expect(clips[0]?.blocks).toHaveLength(50);
  });

  it("coupe un long monologue sans rien perdre", () => {
    silence(1_000);
    // Une vraie voix baisse par instants : le bruit de fond n'est pas réévalué.
    for (let seconds = 0; seconds < 250; seconds += 1) {
      speak(900);
      silence(100);
    }
    recorder.flush();

    const blocks = clips.reduce((sum, clip) => sum + clip.blocks.length, 0);
    expect(clips.map((clip) => clip.blocks.length).slice(0, 2)).toEqual([1_200, 1_200]);
    expect(blocks).toBe(2_503);
  });

  it("reste sous la limite de prises de parole du serveur, même hachées", () => {
    for (let count = 0; count < 200; count += 1) {
      speak(200);
      silence(800);
    }
    recorder.flush();

    expect(Math.max(...clips.map((clip) => clip.pieces.length))).toBeLessThanOrEqual(130);
  });

  it("ignore un claquement isolé", () => {
    silence(1_000);
    speak(100);
    silence(1_000);
    recorder.flush();

    expect(clips).toEqual([]);
  });

  it("s'habitue à un bruit de fond constant", () => {
    hear(0.02, 60_000);
    recorder.flush();
    clips = [];

    hear(0.02, 60_000);
    recorder.flush();

    expect(clips).toEqual([]);
  });

  it("envoie la phrase en cours à l'arrêt", () => {
    silence(500);
    speak(1_500);
    recorder.flush();

    expect(clips).toHaveLength(1);
  });
});

/** Ouverture du micro de l'ordinateur et lecture du son par blocs de 100 ms. */
import { BLOCK_MS, SAMPLE_RATE } from "./speechClips";

const WORKLET_URL = "/audio/microphone-worklet.js";

export interface Microphone {
  close(): void;
}

/**
 * Ouvre le micro. Le navigateur demande l'autorisation la première fois.
 *
 * Discord garde son propre accès au même micro : les deux ne se gênent pas.
 *
 * @param onBlock reçoit chaque bloc et son heure de début.
 * @param onLost le micro a été débranché ou son autorisation retirée.
 * @throws {DOMException} si l'accès est refusé ou si aucun micro n'est branché.
 */
export async function openMicrophone(
  onBlock: (block: Float32Array, at: number) => void,
  onLost: () => void,
): Promise<Microphone> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  const context = new AudioContext({ sampleRate: SAMPLE_RATE });
  const close = (): void => {
    stream.getTracks().forEach((track) => track.stop());
    if (context.state !== "closed") {
      void context.close();
    }
  };
  try {
    await context.audioWorklet.addModule(WORKLET_URL);
    const reader = new AudioWorkletNode(context, "microphone-reader", { numberOfOutputs: 0 });
    reader.port.onmessage = (event: MessageEvent<Float32Array>) =>
      onBlock(event.data, Date.now() - BLOCK_MS);
    context.createMediaStreamSource(stream).connect(reader);
    await context.resume();
  } catch (error) {
    close();
    throw error;
  }
  stream.getAudioTracks().forEach((track) => track.addEventListener("ended", onLost));
  return { close };
}

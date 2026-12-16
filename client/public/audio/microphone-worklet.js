/**
 * Regroupe le son du micro en blocs de 100 ms (16 kHz) et les transmet à la page.
 *
 * Ce code tourne dans le fil audio du navigateur : l'écoute continue même quand
 * l'onglet est en arrière-plan.
 */
const BLOCK_LENGTH = 1600;

class MicrophoneReader extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Float32Array(BLOCK_LENGTH);
    this.filled = 0;
  }

  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel !== undefined) {
      for (const sample of channel) {
        this.block[this.filled++] = sample;
        if (this.filled === BLOCK_LENGTH) {
          this.port.postMessage(this.block, [this.block.buffer]);
          this.block = new Float32Array(BLOCK_LENGTH);
          this.filled = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("microphone-reader", MicrophoneReader);

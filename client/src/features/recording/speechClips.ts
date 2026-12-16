/**
 * Découpe l'écoute continue du micro en extraits qui ne contiennent que la parole.
 *
 * Les silences sont retirés et plusieurs prises de parole sont réunies dans un
 * même extrait : le service de transcription limite le nombre d'envois. Chaque
 * prise de parole garde son heure, pour ranger ensuite les paroles de tous.
 */

export const SAMPLE_RATE = 16_000;
export const BLOCK_MS = 100;

/** Son gardé avant et après la parole, pour ne couper aucun mot. */
const LEAD_BLOCKS = 3;
const TAIL_BLOCKS = 7;
/** Plus court, c'est un claquement ou un clic. */
const MIN_VOICED_BLOCKS = 2;
/**
 * Deux minutes de parole, ou cinq minutes d'attente : l'offre gratuite de
 * transcription compte les envois de toute la table, sur la journée.
 */
const MAX_CLIP_BLOCKS = 1_200;
const MAX_WAIT_MS = 300_000;

const MIN_LEVEL = 0.006;
const VOICE_OVER_NOISE = 3;
const NOISE_RISE = 1.005;

export interface ClipPiece {
  /** Position de la prise de parole dans l'extrait. */
  readonly offsetMs: number;
  readonly spokenAt: number;
}

export interface Clip {
  readonly blocks: readonly Float32Array[];
  readonly pieces: readonly ClipPiece[];
}

function level(block: Float32Array): number {
  let sum = 0;
  for (const sample of block) {
    sum += sample * sample;
  }
  return Math.sqrt(sum / block.length);
}

export class SpeechClips {
  private noise = MIN_LEVEL / VOICE_OVER_NOISE;
  private lead: Float32Array[] = [];
  private speech: Float32Array[] | null = null;
  private speechStart = 0;
  private voiced = 0;
  private silent = 0;
  private blocks: Float32Array[] = [];
  private pieces: ClipPiece[] = [];

  constructor(private readonly onClip: (clip: Clip) => void) {}

  /** Ajoute un bloc de 100 ms, commencé à l'heure `at`. */
  push(block: Float32Array, at: number): void {
    const isVoice = this.hearsVoice(block);
    if (this.speech === null) {
      if (isVoice) {
        this.speech = [...this.lead, block];
        this.speechStart = at - this.lead.length * BLOCK_MS;
        this.lead = [];
        this.voiced = 1;
        this.silent = 0;
      } else {
        this.lead = [...this.lead, block].slice(-LEAD_BLOCKS);
      }
    } else {
      this.speech.push(block);
      this.voiced += isVoice ? 1 : 0;
      this.silent = isVoice ? 0 : this.silent + 1;
      if (this.silent >= TAIL_BLOCKS) {
        this.endSpeech();
      }
    }
    this.sendWhenReady(at);
  }

  /** Envoie ce qui reste : pause, arrêt de la partie ou départ. */
  flush(): void {
    this.endSpeech();
    this.send();
    this.lead = [];
  }

  /** Compare au bruit de fond, qui s'apprend dans les silences et remonte lentement. */
  private hearsVoice(block: Float32Array): boolean {
    const current = level(block);
    this.noise = Math.min(current, this.noise * NOISE_RISE + 1e-7);
    return current > Math.max(this.noise * VOICE_OVER_NOISE, MIN_LEVEL);
  }

  private endSpeech(): void {
    if (this.speech !== null && this.voiced >= MIN_VOICED_BLOCKS) {
      this.pieces.push({ offsetMs: this.blocks.length * BLOCK_MS, spokenAt: this.speechStart });
      this.blocks.push(...this.speech);
    }
    this.speech = null;
  }

  private sendWhenReady(at: number): void {
    if (this.blocks.length + (this.speech?.length ?? 0) >= MAX_CLIP_BLOCKS) {
      this.endSpeech();
      this.send();
      return;
    }
    const first = this.pieces[0];
    if (this.speech === null && first !== undefined && at - first.spokenAt >= MAX_WAIT_MS) {
      this.send();
    }
  }

  private send(): void {
    if (this.blocks.length > 0) {
      this.onClip({ blocks: this.blocks, pieces: this.pieces });
    }
    this.blocks = [];
    this.pieces = [];
  }
}

/**
 * Effets sonores de l'interface, synthétisés avec Web Audio : aucun fichier,
 * donc aucun droit d'auteur. Muets tant que le son n'est pas activé.
 */
type Sound = "hover" | "click" | "whoosh" | "back" | "open" | "enter" | "success" | "tick";

const VOLUME = 0.5;

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let noise: AudioBuffer | null = null;
let enabled = false;

function setup() {
  if (ctx) return;
  ctx = new AudioContext();
  master = ctx.createGain();
  master.gain.value = VOLUME;
  master.connect(ctx.destination);
  noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
  const data = noise.getChannelData(0);
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
}

/** Enveloppe : montée rapide puis extinction */
function envelope(at: number, attack: number, duration: number, peak: number) {
  const g = ctx!.createGain();
  g.gain.setValueAtTime(0.0001, at);
  g.gain.exponentialRampToValueAtTime(peak, at + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, at + duration);
  g.connect(master!);
  return g;
}

/** Note qui glisse d'une fréquence à une autre */
function tone(from: number, to: number, duration: number, peak: number, delay = 0, type: OscillatorType = "sine") {
  const at = ctx!.currentTime + delay;
  const osc = ctx!.createOscillator();
  osc.type = type;
  osc.frequency.setValueAtTime(from, at);
  osc.frequency.exponentialRampToValueAtTime(to, at + duration);
  osc.connect(envelope(at, 0.008, duration, peak));
  osc.start(at);
  osc.stop(at + duration + 0.02);
}

/** Souffle : bruit filtré dont la hauteur balaie de `from` à `to` */
function air(from: number, to: number, duration: number, peak: number, q = 1.2) {
  const at = ctx!.currentTime;
  const src = ctx!.createBufferSource();
  src.buffer = noise;
  src.loop = true;
  const filter = ctx!.createBiquadFilter();
  filter.type = "bandpass";
  filter.Q.value = q;
  filter.frequency.setValueAtTime(from, at);
  filter.frequency.exponentialRampToValueAtTime(to, at + duration * 0.7);
  src.connect(filter);
  filter.connect(envelope(at, duration * 0.35, duration, peak));
  src.start(at, Math.random() * 0.5);
  src.stop(at + duration + 0.02);
}

const sounds: Record<Sound, () => void> = {
  hover: () => tone(880, 1180, 0.07, 0.05),
  click: () => tone(520, 240, 0.08, 0.14, 0, "triangle"),
  tick: () => tone(1500, 1100, 0.03, 0.018, 0, "triangle"),
  // Voyage vers une planète : souffle montant et note qui décolle
  whoosh: () => {
    air(260, 2200, 0.75, 0.32);
    tone(170, 420, 0.5, 0.09);
  },
  back: () => {
    air(1800, 240, 0.65, 0.26);
    tone(400, 180, 0.45, 0.08);
  },
  // Ouverture d'un rapport : feuille qu'on tourne, puis deux notes
  open: () => {
    air(1200, 4200, 0.28, 0.2, 0.7);
    tone(523, 523, 0.22, 0.07, 0.08);
    tone(784, 784, 0.32, 0.07, 0.17);
  },
  enter: () => {
    air(180, 2600, 1.4, 0.34);
    [262, 392, 523, 784].forEach((f, i) => tone(f, f, 0.7, 0.08, 0.12 * i));
  },
  success: () => {
    tone(659, 659, 0.14, 0.09);
    tone(988, 988, 0.24, 0.09, 0.09);
  },
};

export const sfx = {
  /** À appeler depuis un clic : les navigateurs bloquent le son avant un geste */
  setEnabled(on: boolean) {
    enabled = on;
    if (!on) return;
    setup();
    void ctx?.resume();
  },
  play(name: Sound) {
    if (enabled && ctx?.state !== "closed" && ctx) sounds[name]();
  },
};

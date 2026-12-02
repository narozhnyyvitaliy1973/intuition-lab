<script setup lang="ts">
// Full-screen stimulus. RED = emotional (sudden saturated red + harsh sound), BLACK = calm
// (dark neutral screen, silence). RED comes in 4 variants (drawn by the server after the
// outcome) so the response does not habituate. No flicker: a single onset (photosensitivity).
import { ref, watch } from 'vue'

interface Stimulus { id?: string; n: number; outcome: string; variant?: number; text?: string }
const props = defineProps<{ stimulus: Stimulus | null; seconds: number; audio: AudioContext | null }>()
const visible = ref<Stimulus | null>(null)
let timer: number | undefined

function envelope(ctx: AudioContext, start: number, length: number, peak = 0.9): GainNode {
  const gain = ctx.createGain()
  gain.gain.setValueAtTime(0.0001, start)
  gain.gain.exponentialRampToValueAtTime(peak, start + 0.01)
  gain.gain.exponentialRampToValueAtTime(0.0001, start + length)
  gain.connect(ctx.destination)
  return gain
}
function tone(ctx: AudioContext, out: AudioNode, type: OscillatorType, f0: number, f1: number, start: number, length: number): void {
  const osc = ctx.createOscillator()
  osc.type = type
  osc.frequency.setValueAtTime(f0, start)
  if (f1 !== f0) osc.frequency.exponentialRampToValueAtTime(f1, start + length)
  osc.connect(out)
  osc.start(start)
  osc.stop(start + length)
}
function noise(ctx: AudioContext, out: AudioNode, start: number, length: number): void {
  const buf = ctx.createBuffer(1, Math.floor(ctx.sampleRate * length), ctx.sampleRate)
  const data = buf.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  const src = ctx.createBufferSource()
  src.buffer = buf
  src.connect(out)
  src.start(start)
}
function harshSound(ctx: AudioContext, variant: number): void {
  const t = ctx.currentTime
  if (variant === 1) {
    // falling siren sweep
    const g = envelope(ctx, t, 0.6)
    tone(ctx, g, 'sawtooth', 1800, 500, t, 0.6)
    tone(ctx, g, 'square', 1200, 350, t, 0.6)
  } else if (variant === 2) {
    // low buzz with a piercing whistle
    const g = envelope(ctx, t, 0.5)
    tone(ctx, g, 'square', 110, 110, t, 0.5)
    tone(ctx, g, 'sine', 2600, 2600, t, 0.5)
    noise(ctx, envelope(ctx, t, 0.15, 0.6), t, 0.15)
  } else if (variant === 3) {
    // two sharp hits
    for (const s of [t, t + 0.18]) {
      const g = envelope(ctx, s, 0.16)
      tone(ctx, g, 'square', 1000, 1000, s, 0.16)
      tone(ctx, g, 'square', 1414, 1414, s, 0.16)
      noise(ctx, g, s, 0.16)
    }
  } else {
    // dissonant chord with a noise burst
    const g = envelope(ctx, t, 0.45)
    for (const f of [880, 1245, 1661]) tone(ctx, g, 'square', f, f, t, 0.45)
    noise(ctx, g, t, 0.45)
  }
}

const RED_TEXT = ['◆ RED', '⚠', '!', '◆ RED ◆']

watch(
  () => props.stimulus?.id ?? props.stimulus?.n,
  (key) => {
    if (key == null || !props.stimulus) return
    if (props.stimulus.outcome !== 'RED' && props.stimulus.outcome !== 'BLACK') return // lotto: LottoStage
    visible.value = { ...props.stimulus }
    if (props.stimulus.outcome === 'RED' && props.audio) harshSound(props.audio, props.stimulus.variant ?? 0)
    window.clearTimeout(timer)
    timer = window.setTimeout(() => (visible.value = null), props.seconds * 1000)
  },
)
</script>

<template>
  <div
    v-if="visible"
    class="stimulus"
    :class="[visible.outcome.toLowerCase(), visible.outcome === 'RED' ? `v${visible.variant ?? 0}` : '', (visible.text ?? '').length > 3 ? 'long' : '']"
    role="img"
    :aria-label="`Stimulus ${visible.outcome}`"
  >
    <span>{{ visible.outcome === 'ITEM' ? visible.text : visible.outcome === 'RED' ? RED_TEXT[visible.variant ?? 0] : '■ BLACK' }}</span>
  </div>
</template>

<style scoped>
.stimulus { position: fixed; inset: 0; z-index: 100; display: flex; align-items: center; justify-content: center; }
.stimulus.red { background: #ff0000; color: #fff; animation: hit 0.6s ease-out; }
.stimulus.red span { font-size: 22vmin; font-weight: 900; letter-spacing: 0.05em; text-shadow: 0 0 40px #7f0000; }
.stimulus.red.v1 { background: repeating-linear-gradient(45deg, #ff0000 0 30vmin, #000 30vmin 45vmin); }
.stimulus.red.v1 span { font-size: 40vmin; color: #ffeb3b; text-shadow: 0 0 30px #000; }
.stimulus.red.v2 { background: radial-gradient(circle, #ff3b3b 0%, #d00000 45%, #3a0000 100%); animation: grow 0.4s ease-out; }
.stimulus.red.v2 span { font-size: 60vmin; }
.stimulus.red.v3 { box-shadow: inset 0 0 0 4vmin #fff; animation: shake 0.35s ease-out; }
.stimulus.black { background: #141414; color: #6b7280; animation: calm 1.2s ease-in; }
.stimulus.black span { font-size: 6vmin; font-weight: 400; }
/* Lotto: every item looks the same — neutral background, large number, no animation */
.stimulus.item { background: #1f2937; color: #f8fafc; }
.stimulus.item span { font-size: 30vmin; font-weight: 700; font-variant-numeric: tabular-nums; }
.stimulus.item.long span { font-size: 16vmin; }
@keyframes hit { from { transform: scale(1.15); } to { transform: scale(1); } }
@keyframes grow { from { transform: scale(0.6); } to { transform: scale(1); } }
@keyframes shake { 0% { transform: translateX(-3vmin); } 50% { transform: translateX(2vmin); } 100% { transform: translateX(0); } }
@keyframes calm { from { opacity: 0; } to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .stimulus { animation: none; } }
</style>

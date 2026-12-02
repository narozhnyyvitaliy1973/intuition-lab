<script setup lang="ts">
// Lotto draw stage: a white ball rolls in along the track and stops in the centre; every ball
// looks the same. Irritants (own 10 s slot, never with a number): a harsh sound with a single
// red flash and a shake — no flicker. Background: optional local photo, else a drawn studio.
import { computed, onMounted, ref, watch } from 'vue'

interface Stim { id?: string; n: number; outcome: string; variant?: number; text?: string; kind?: string }
const props = withDefaults(
  defineProps<{ stimulus: Stim | null; seconds: number; audio: AudioContext | null; drawDate: string; shown: number; total: number; title?: string; game?: 'lotto' | 'keno' }>(),
  { title: 'LOTTO 6 aus 49', game: 'lotto' },
)

const bg = ref<string | null>(null)
const ball = ref<{ key: string; text: string; superzahl: boolean; leaving: boolean } | null>(null)
const irritant = ref<{ key: string; variant: number } | null>(null)
const relax = ref(false)
let leaveTimer: number | undefined
let irrTimer: number | undefined

// KENO board: the participant's picture has 2 rows of 10 result cells at the bottom (the 20 drawn
// numbers in ascending order). Cell geometry is measured on data/keno-background.jpg (1909x962).
const aspect = ref(1909 / 962)
const BOARD = { w: 1909, h: 962, x0: 145, dx: 176, rows: [831, 921] }
const board = computed(() => props.game === 'keno' && !!bg.value)
const cells = Array.from({ length: 20 }, (_, k) => ({
  left: `${((BOARD.x0 + (k % 10) * BOARD.dx) / BOARD.w) * 100}%`,
  top: `${((BOARD.rows[Math.floor(k / 10)] ?? 0) / BOARD.h) * 100}%`,
}))
function comb(n: number, k: number): number {
  if (k < 0 || k > n) return 0
  let r = 1
  for (let i = 1; i <= k; i++) r = (r * (n - k + i)) / i
  return r
}
// If number n is drawn (20 of 70, shown sorted), the chance that it lands in cell k (1..20) is
// C(n-1, k-1) * C(70-n, 20-k) / C(69, 19); shown relative to the most likely cell (1 = brightest).
function cellWeights(n: number): number[] {
  const p = Array.from({ length: 20 }, (_, i) => comb(n - 1, i) * comb(70 - n, 19 - i))
  const max = Math.max(...p)
  return p.map((x) => (max > 0 ? x / max : 0))
}
const weights = computed(() => {
  const n = Number(ball.value?.text)
  return board.value && ball.value && !ball.value.superzahl && n >= 1 && n <= 70 ? cellWeights(n) : null
})

onMounted(async () => {
  try {
    const r = await fetch(`/api/${props.game}/background`, { cache: 'no-store' })
    if (r.ok) {
      bg.value = URL.createObjectURL(await r.blob())
      const img = new Image()
      img.onload = () => { if (img.naturalHeight) aspect.value = img.naturalWidth / img.naturalHeight }
      img.src = bg.value
    }
  } catch {
    bg.value = null
  }
})

function noise(ctx: AudioContext, out: AudioNode, start: number, length: number): void {
  const buf = ctx.createBuffer(1, Math.floor(ctx.sampleRate * length), ctx.sampleRate)
  const d = buf.getChannelData(0)
  for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length)
  const src = ctx.createBufferSource()
  src.buffer = buf
  src.connect(out)
  src.start(start)
}
function gainAt(ctx: AudioContext, start: number, length: number, peak = 0.9): GainNode {
  const g = ctx.createGain()
  g.gain.setValueAtTime(0.0001, start)
  g.gain.exponentialRampToValueAtTime(peak, start + 0.005)
  g.gain.exponentialRampToValueAtTime(0.0001, start + length)
  g.connect(ctx.destination)
  return g
}
function irritantSound(ctx: AudioContext, variant: number): void {
  const t = ctx.currentTime
  if (variant === 1) {
    // three fast piercing alarm beeps
    for (const s of [t, t + 0.16, t + 0.32]) {
      const osc = ctx.createOscillator()
      osc.type = 'square'
      osc.frequency.setValueAtTime(2500, s)
      osc.connect(gainAt(ctx, s, 0.12))
      osc.start(s)
      osc.stop(s + 0.12)
    }
  } else if (variant === 2) {
    // crash: noise burst through a falling band-pass
    const f = ctx.createBiquadFilter()
    f.type = 'bandpass'
    f.frequency.setValueAtTime(4000, t)
    f.frequency.exponentialRampToValueAtTime(600, t + 0.6)
    f.connect(gainAt(ctx, t, 0.7, 1))
    noise(ctx, f, t, 0.7)
  } else {
    // harsh buzz with noise
    const g = gainAt(ctx, t, 0.5)
    const osc = ctx.createOscillator()
    osc.type = 'sawtooth'
    osc.frequency.setValueAtTime(140, t)
    osc.connect(g)
    osc.start(t)
    osc.stop(t + 0.5)
    noise(ctx, g, t, 0.5)
  }
}

watch(
  () => props.stimulus?.id,
  (id) => {
    const s = props.stimulus
    if (!id || !s) return
    if (s.outcome === 'IRRITANT') {
      irritant.value = { key: id, variant: s.variant ?? 0 }
      if (props.audio) irritantSound(props.audio, s.variant ?? 0)
      window.clearTimeout(irrTimer)
      irrTimer = window.setTimeout(() => (irritant.value = null), 900)
      return
    }
    if (s.outcome === 'RELAX') {
      relax.value = true
      if (ball.value) ball.value.leaving = true
      window.clearTimeout(leaveTimer)
      leaveTimer = window.setTimeout(() => (ball.value = null), 800)
      return
    }
    if (s.outcome !== 'ITEM') return
    relax.value = false
    ball.value = { key: id, text: s.text ?? '', superzahl: s.kind === 's', leaving: false }
    window.clearTimeout(leaveTimer)
    leaveTimer = window.setTimeout(() => { if (ball.value) ball.value.leaving = true }, props.seconds * 1000)
  },
  { immediate: true },
)
</script>

<template>
  <div class="stage" :class="{ shake: irritant, boardmode: board }" role="img" :aria-label="ball ? `Lotto ball ${ball.text}` : 'Lotto draw'">
    <div :class="board ? 'board' : 'plain'" :style="board ? { aspectRatio: String(aspect), width: `min(100vw, calc(100vh * ${aspect}))` } : {}">
      <div class="photo" :style="bg ? { backgroundImage: `url(${bg})` } : {}" />
      <template v-if="!board">
        <div class="shade" />
        <div class="track" />
      </template>
      <p v-if="relax && !ball" class="relax">Расслабьтесь</p>
      <div v-if="ball" :key="ball.key" class="slot" :class="{ leaving: ball.leaving }">
        <p v-if="ball.superzahl" class="label">Superzahl</p>
        <div class="ball" :class="{ sz: ball.superzahl }"><span>{{ ball.text }}</span></div>
      </div>
      <template v-if="weights && !ball?.leaving">
        <span
          v-for="(w, k) in weights" v-show="w >= 0.03" :key="k" class="cell"
          :style="{ left: cells[k]?.left, top: cells[k]?.top, opacity: Math.max(w, 0.12) }"
          :aria-label="`cell ${k + 1}: ${Math.round(w * 100)} %`"
        >{{ ball?.text }}</span>
      </template>
    </div>
    <header>
      <span>{{ title }} · Ziehung {{ drawDate }}</span>
      <span>{{ shown }} / {{ total }}</span>
    </header>
    <div v-if="irritant" :key="irritant.key" class="flash"><span>STÖRUNG</span></div>
  </div>
</template>

<style scoped>
.stage { position: fixed; inset: 0; z-index: 90; overflow: hidden; color: #f8fafc;
  background: radial-gradient(ellipse at 50% 35%, #1e3a8a 0%, #0b1a4a 55%, #050a1e 100%); }
.photo { position: absolute; inset: 0; background-size: cover; background-position: center; }
.shade { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(5, 10, 30, 0.45), rgba(5, 10, 30, 0.75)); }
header { position: absolute; top: 2vmin; left: 3vmin; right: 3vmin; display: flex; justify-content: space-between;
  font: 600 2.4vmin system-ui; letter-spacing: 0.08em; opacity: 0.8; }
.track { position: absolute; left: 0; right: 0; top: 74%; height: 1.2vmin;
  background: linear-gradient(90deg, transparent, #cbd5e1 15%, #f8fafc 50%, #cbd5e1 85%, transparent); opacity: 0.6; }
.slot { position: absolute; left: 50%; top: 74%; transform: translate(-50%, -100%); display: flex; flex-direction: column; align-items: center; }
.slot.leaving { animation: leave 0.8s ease-in forwards; }
.label { margin: 0 0 1.5vmin; font: 800 4vmin system-ui; color: #facc15; letter-spacing: 0.1em; }
.ball { width: 34vmin; height: 34vmin; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  background: radial-gradient(circle at 35% 30%, #ffffff 0%, #f1f5f9 35%, #cbd5e1 75%, #94a3b8 100%);
  box-shadow: 0 3vmin 4vmin rgba(0, 0, 0, 0.55), inset -2vmin -2vmin 4vmin rgba(15, 23, 42, 0.25);
  animation: roll 1.1s cubic-bezier(0.2, 0.7, 0.3, 1) both; }
.ball.sz { box-shadow: 0 0 0 1.2vmin #facc15, 0 3vmin 4vmin rgba(0, 0, 0, 0.55), inset -2vmin -2vmin 4vmin rgba(15, 23, 42, 0.25); }
.ball span { font: 900 15vmin 'Futura', 'Century Gothic', 'Arial Black', sans-serif; color: #0f172a; font-variant-numeric: tabular-nums; }
.relax { position: absolute; left: 0; right: 0; top: 40%; margin: 0; text-align: center;
  font: 300 7vmin system-ui; letter-spacing: 0.06em; color: #cbd5e1; animation: calm 1.5s ease-in both; }
@keyframes calm { from { opacity: 0; } to { opacity: 0.85; } }
.flash { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  background: rgba(220, 0, 0, 0.85); animation: fade 0.9s ease-out forwards; }
.flash span { font: 900 14vmin system-ui; letter-spacing: 0.08em; color: #fff; }
.stage.shake { animation: shake 0.5s ease-out; }
@keyframes roll { from { transform: translateX(-75vw) rotate(-600deg); } 85% { transform: translateX(1.5vmin) rotate(6deg); } to { transform: translateX(0) rotate(0); } }
@keyframes leave { to { transform: translate(60vw, -100%) rotate(400deg); opacity: 0; } }
@keyframes fade { from { opacity: 1; } to { opacity: 0; } }
@keyframes shake { 0%, 100% { transform: translate(0, 0); } 20% { transform: translate(-2vmin, 1vmin); } 40% { transform: translate(2vmin, -1vmin); } 60% { transform: translate(-1vmin, 0); } 80% { transform: translate(1vmin, 0); } }
@media (prefers-reduced-motion: reduce) { .ball, .slot.leaving, .stage.shake { animation: none; } }
.plain { position: absolute; inset: 0; }
/* KENO board mode: the whole picture is visible (contain), cells are placed in its coordinates */
.stage.boardmode { background: #acdbe2; color: #334155; }
.board { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
  container-type: size; }
.board .photo { background-size: 100% 100%; }
.board .slot { top: 44%; left: 48.8%; transform: translate(-50%, -50%); }
.board .slot.leaving { animation: leave-board 0.8s ease-in forwards; }
.board .relax { top: 40%; color: #475569; }
.board .cell { position: absolute; transform: translate(-50%, -50%); font: 800 5.6cqh 'Futura', 'Century Gothic', 'Arial Black', sans-serif;
  color: #6b1f63; font-variant-numeric: tabular-nums; transition: opacity 0.6s ease; }
.boardmode header { opacity: 0.6; }
@keyframes leave-board { to { transform: translate(60vw, -50%) rotate(400deg); opacity: 0; } }
</style>

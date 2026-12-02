<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { Segment } from './api'

const props = withDefaults(
  defineProps<{
    samples?: number[]
    segments?: Segment[]
    rateHz?: number
    baselineN?: number
    windowN?: number
    height?: number
    unit?: string
    markers?: { t: number; color: string; label: string }[]
  }>(),
  { samples: () => [], segments: () => [], rateHz: 50, baselineN: 0, windowN: 0, height: 260, unit: '', markers: () => [] },
)
const canvas = ref<HTMLCanvasElement | null>(null)
const segs = computed<Segment[]>(() =>
  props.segments.length ? props.segments : [{ t_offset_s: 0, samples: props.samples }],
)

function draw(): void {
  const el = canvas.value
  if (!el) return
  const width = el.clientWidth || 900
  const height = props.height
  const dpr = window.devicePixelRatio || 1
  el.width = width * dpr
  el.height = height * dpr
  const ctx = el.getContext('2d')
  if (!ctx) return
  ctx.scale(dpr, dpr)
  ctx.clearRect(0, 0, width, height)
  const all = segs.value.flatMap((s) => s.samples)
  if (all.length < 2) return
  const dt = 1 / props.rateHz
  const tEnd = Math.max(...segs.value.map((s) => s.t_offset_s + (s.samples.length - 1) * dt))
  const ml = props.unit ? 70 : 52, mb = 22, mt = 8, mr = 8
  let lo = Math.min(...all), hi = Math.max(...all)
  const pad = Math.max(props.unit ? 0.05 : 8, (hi - lo) * 0.1)
  lo -= pad
  hi += pad
  const x = (t: number) => ml + ((width - ml - mr) * t) / (tEnd || 1)
  const y = (v: number) => mt + (height - mt - mb) * (1 - (v - lo) / (hi - lo))
  const first = segs.value[0]
  if (props.baselineN > 0 && first) {
    ctx.fillStyle = '#e8eef2'
    ctx.fillRect(x(0), mt, x(props.baselineN * dt) - x(0), height - mt - mb)
  }
  if (props.windowN > 0 && first && props.windowN < first.samples.length) {
    ctx.fillStyle = '#f1f5f9'
    ctx.fillRect(x(props.windowN * dt), mt, x(tEnd) - x(props.windowN * dt), height - mt - mb)
  }
  // gaps between captures: no data
  ctx.fillStyle = 'rgba(254, 202, 202, 0.6)'
  segs.value.forEach((s, i) => {
    const next = segs.value[i + 1]
    if (!next) return
    const a = x(s.t_offset_s + (s.samples.length - 1) * dt)
    ctx.fillRect(a, mt, Math.max(1, x(next.t_offset_s) - a), height - mt - mb)
  })
  ctx.strokeStyle = '#cbd5e1'
  ctx.strokeRect(ml, mt, width - ml - mr, height - mt - mb)
  ctx.fillStyle = '#475569'
  ctx.font = '11px system-ui'
  for (const f of [0, 0.5, 1]) {
    const v = lo + (hi - lo) * f
    ctx.fillText(props.unit ? `${v.toFixed(2)} ${props.unit}` : v.toFixed(0), 2, y(v) + 4)
  }
  const step = tEnd > 60 ? 10 : tEnd > 20 ? 5 : 1
  for (let t = 0; t <= tEnd; t += step) ctx.fillText(`${t}s`, x(t) - 6, height - 6)
  ctx.strokeStyle = '#0f766e'
  ctx.lineWidth = 1.5
  for (const s of segs.value) {
    ctx.beginPath()
    s.samples.forEach((v, i) => {
      const px = x(s.t_offset_s + i * dt)
      if (i === 0) ctx.moveTo(px, y(v))
      else ctx.lineTo(px, y(v))
    })
    ctx.stroke()
  }
  // stimulus onsets
  ctx.lineWidth = 2
  for (const m of props.markers) {
    ctx.strokeStyle = m.color
    ctx.fillStyle = m.color
    ctx.beginPath()
    ctx.moveTo(x(m.t), mt)
    ctx.lineTo(x(m.t), height - mb)
    ctx.stroke()
    ctx.fillText(m.label, x(m.t) + 3, mt + 12)
  }
}

onMounted(draw)
watch([segs, () => props.markers], draw)
</script>

<template>
  <canvas
    ref="canvas"
    class="chart"
    :style="{ height: `${height}px` }"
    role="img"
    aria-label="GSR signal in ADC counts over time; shaded red bands are gaps between captures"
  />
</template>

<style scoped>
.chart { width: 100%; display: block; background: #fff; }
</style>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'

export interface Series { name: string; values: number[]; color: string }
const props = withDefaults(defineProps<{ lines: Series[]; stepS: number; unit?: string; marker?: number; height?: number }>(),
  { unit: 'µS', marker: undefined, height: 200 })
const canvas = ref<HTMLCanvasElement | null>(null)

function draw(): void {
  const el = canvas.value
  if (!el) return
  const width = el.clientWidth || 600
  const height = props.height
  const dpr = window.devicePixelRatio || 1
  el.width = width * dpr
  el.height = height * dpr
  const ctx = el.getContext('2d')
  if (!ctx) return
  ctx.scale(dpr, dpr)
  ctx.clearRect(0, 0, width, height)
  const all = props.lines.flatMap((l) => l.values)
  if (all.length < 2) return
  const n = Math.max(...props.lines.map((l) => l.values.length))
  const ml = 64, mr = 90, mt = 8, mb = 22
  let lo = Math.min(0, ...all), hi = Math.max(0, ...all)
  const pad = Math.max(0.01, (hi - lo) * 0.1)
  lo -= pad
  hi += pad
  const x = (i: number) => ml + ((width - ml - mr) * i) / Math.max(1, n - 1)
  const y = (v: number) => mt + (height - mt - mb) * (1 - (v - lo) / (hi - lo))
  ctx.strokeStyle = '#cbd5e1'
  ctx.strokeRect(ml, mt, width - ml - mr, height - mt - mb)
  ctx.fillStyle = '#475569'
  ctx.font = '11px system-ui'
  for (const v of [lo + pad, 0, hi - pad]) ctx.fillText(`${v.toFixed(2)} ${props.unit}`, 2, y(v) + 4)
  const total = (n - 1) * props.stepS
  for (let t = 0; t <= total + 1e-9; t += total > 8 ? 2 : 1) ctx.fillText(`${t}s`, x(t / props.stepS) - 6, height - 6)
  ctx.setLineDash([4, 3])
  ctx.strokeStyle = '#94a3b8'
  ctx.beginPath()
  ctx.moveTo(x(0), y(0))
  ctx.lineTo(x(n - 1), y(0))
  ctx.stroke()
  if (props.marker != null) {
    ctx.strokeStyle = '#64748b'
    ctx.beginPath()
    ctx.moveTo(x(props.marker / props.stepS), mt)
    ctx.lineTo(x(props.marker / props.stepS), height - mb)
    ctx.stroke()
  }
  ctx.setLineDash([])
  props.lines.forEach((line, k) => {
    ctx.strokeStyle = line.color
    ctx.lineWidth = 2
    ctx.beginPath()
    line.values.forEach((v, i) => (i === 0 ? ctx.moveTo(x(i), y(v)) : ctx.lineTo(x(i), y(v))))
    ctx.stroke()
    ctx.fillStyle = line.color
    ctx.fillText(line.name, width - mr + 8, mt + 14 + k * 15)
  })
}
onMounted(draw)
watch(() => props.lines, draw, { deep: true })
</script>

<template>
  <canvas ref="canvas" class="chart" :style="{ height: `${height}px` }" role="img" aria-label="Mean GSR change per stimulus type" />
</template>

<style scoped>
.chart { width: 100%; display: block; background: #fff; }
</style>

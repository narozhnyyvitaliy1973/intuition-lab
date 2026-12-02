<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'

export interface Line { name: string; values: number[]; color: string }
const props = withDefaults(defineProps<{ lines: Line[]; height?: number }>(), { height: 220 })
const canvas = ref<HTMLCanvasElement | null>(null)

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
  const ml = 44, mr = 140, mt = 8, mb = 22
  const n = Math.max(2, ...props.lines.map((l) => l.values.length))
  const x = (i: number) => ml + ((width - ml - mr) * i) / (n - 1)
  const y = (v: number) => mt + (height - mt - mb) * (1 - v)
  ctx.strokeStyle = '#cbd5e1'
  ctx.strokeRect(ml, mt, width - ml - mr, height - mt - mb)
  ctx.fillStyle = '#475569'
  ctx.font = '11px system-ui'
  for (const v of [0, 0.5, 1]) ctx.fillText(`${v * 100}%`, 6, y(v) + 4)
  ctx.fillText(`trial ${n}`, width - mr - 40, height - 6)
  ctx.setLineDash([5, 4])
  ctx.strokeStyle = '#94a3b8'
  ctx.beginPath()
  ctx.moveTo(x(0), y(0.5))
  ctx.lineTo(x(n - 1), y(0.5))
  ctx.stroke()
  ctx.setLineDash([])
  props.lines.forEach((line, k) => {
    ctx.strokeStyle = line.color
    ctx.lineWidth = line.name.startsWith('m-') ? 2 : 1
    ctx.beginPath()
    line.values.forEach((v, i) => (i === 0 ? ctx.moveTo(x(i), y(v)) : ctx.lineTo(x(i), y(v))))
    ctx.stroke()
    ctx.fillStyle = line.color
    ctx.fillText(line.name, width - mr + 8, mt + 14 + k * 15)
  })
  ctx.fillStyle = '#64748b'
  ctx.fillText('dashed = 50 % (H0)', width - mr + 8, height - 6)
}
onMounted(draw)
watch(() => props.lines, draw, { deep: true })
</script>

<template>
  <canvas ref="canvas" class="chart" :style="{ height: `${height}px` }" role="img" aria-label="Cumulative hit rate per model compared with 50 percent" />
</template>

<style scoped>
.chart { width: 100%; display: block; background: #fff; }
</style>

<script setup lang="ts">
import { SECTIONS } from './sections'

defineProps<{ title: string; banner: string }>()
</script>

<template>
  <div class="shell">
    <header class="shell__header">
      <strong>{{ title }}</strong>
      <span
        class="shell__banner"
        role="status"
      >{{ banner }}</span>
    </header>
    <nav aria-label="Sections">
      <ul class="shell__nav">
        <li
          v-for="section in SECTIONS"
          :key="section"
        >
          {{ section }}
        </li>
      </ul>
    </nav>
    <main class="shell__main">
      <slot />
    </main>
  </div>
</template>

<style scoped>
.shell { font-family: system-ui, sans-serif; color: #1d2329; background: #f6f7f8; min-height: 100vh; }
.shell__header { display: flex; gap: 1rem; align-items: center; padding: 0.75rem 1.25rem; border-bottom: 1px solid #d5d9dd; }
.shell__banner { font-size: 0.8rem; letter-spacing: 0.04em; padding: 0.15rem 0.5rem; border: 1px solid #0f766e; color: #0f766e; }
.shell__nav { display: flex; gap: 1.5rem; list-style: none; margin: 0; padding: 0.5rem 1.25rem; }
.shell__main { padding: 1.25rem; }
</style>

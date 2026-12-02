import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  define: { __IL_ROLE__: JSON.stringify('lab') },
  test: { environment: 'jsdom', include: ['src/**/*.test.ts'] },
})

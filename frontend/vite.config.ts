import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// Two builds from one codebase: `--mode lab` (local laboratory) and `--mode showcase` (static site).
export default defineConfig(({ mode }) => {
  const role = mode === 'showcase' ? 'showcase' : 'lab'
  return {
    plugins: [vue()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    define: { __IL_ROLE__: JSON.stringify(role) },
    build: {
      outDir: `dist/${role}`,
      emptyOutDir: true,
      rollupOptions: { input: fileURLToPath(new URL(`./${role}.html`, import.meta.url)) },
    },
    server: {
      host: '127.0.0.1',
      port: 5173,
      proxy: { '/api': 'http://127.0.0.1:8765' },
    },
  }
})

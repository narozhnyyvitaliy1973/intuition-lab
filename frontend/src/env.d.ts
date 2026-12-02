/// <reference types="vite/client" />

declare const __IL_ROLE__: 'lab' | 'showcase'

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<object, object, unknown>
  export default component
}

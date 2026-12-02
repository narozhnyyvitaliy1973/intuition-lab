import { createApp } from 'vue'
import App from './App.vue'
import { IL_LAB_ONLY } from './api'

const app = createApp(App)
app.provide('il-lab-marker', IL_LAB_ONLY)
app.mount('#app')

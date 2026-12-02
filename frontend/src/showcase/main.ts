import { createApp, h } from 'vue'
import AppShell from '@/shared/AppShell.vue'

const app = createApp({
  render: () =>
    h(AppShell, { title: 'Intuition Lab — Research Showcase', banner: 'HISTORICAL RECORDS' }, () =>
      h('p', 'Recorded experiments will appear here. Visitors cannot take part in experiments.'),
    ),
})
app.mount('#app')

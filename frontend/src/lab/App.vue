<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api, type Model, type Segment, type Session, type Status } from './api'
import LineChart from './LineChart.vue'
import RateChart from './RateChart.vue'
import SignalChart from './SignalChart.vue'
import LottoStage from './LottoStage.vue'
import StimulusOverlay from './StimulusOverlay.vue'

type Tab = 'Laboratory' | 'Experiment' | 'Lotto' | 'KENO' | 'Research' | 'AI Studio'
const tabs: Tab[] = ['Laboratory', 'Experiment', 'Lotto', 'KENO', 'Research', 'AI Studio']
const tab = ref<Tab>('Laboratory')
const status = ref<Status | null>(null)
const error = ref('')
const busy = ref(false)

async function guard(fn: () => Promise<void>): Promise<void> {
  error.value = ''
  busy.value = true
  try {
    await fn()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
const loadStatus = async () => { status.value = await api.get<Status>('/api/status') }
const pct = (v: number | null | undefined) => (v == null ? '—' : `${(v * 100).toFixed(1)} %`)

// ---------------------------------------------------------------- Device
interface Device { source: 'esp32' | 'simulated'; provenance: string; host: string | null; udp_port: number; tcp_port: number; busy: boolean }
interface DeviceTest { ok: boolean; error?: string; hint?: string; rows?: number; rate_hz?: number; nonce_fraction?: number; malformed?: number; mean_us?: number; contact?: boolean }
const dev = ref<Device | null>(null)
const devSource = ref<'esp32' | 'simulated'>('esp32')
const devHost = ref('')
const devTest = ref<DeviceTest | null>(null)
async function loadDevice(): Promise<void> {
  dev.value = await api.get<Device>('/api/device')
  devSource.value = dev.value.source
  devHost.value = dev.value.host ?? ''
}
const connect = () =>
  guard(async () => {
    dev.value = await api.post<Device>('/api/device/config', { source: devSource.value, host: devHost.value || null })
    devTest.value = await api.post<DeviceTest>('/api/device/test')
    await loadStatus()
  })
const testDevice = () => guard(async () => { devTest.value = await api.post<DeviceTest>('/api/device/test') })

// ---------------------------------------------------------------- Laboratory
const delay = ref(60)
const seconds = ref(30)
const countdown = ref(0)
let timer: number | undefined
function startCountdown(s: number): void {
  countdown.value = s
  window.clearInterval(timer)
  timer = window.setInterval(() => {
    countdown.value = Math.max(0, countdown.value - 1)
    if (countdown.value === 0) window.clearInterval(timer)
  }, 1000)
}
interface Recording { segments: Segment[]; summary: { n: number; min: number | null; max: number | null; mean: number | null } }
const recording = ref<Recording | null>(null)
const record = () =>
  guard(async () => {
    startCountdown(delay.value)
    try {
      recording.value = await api.post<Recording>('/api/lab/record', { seconds: seconds.value, delay_s: delay.value })
    } finally {
      countdown.value = 0
    }
  })

// ---------------------------------------------------------------- Experiment (automatic series)
const sessions = ref<Session[]>([])
const sessionId = ref('')
const phase = ref<'training' | 'confirmatory'>('training')
const conditions = ref({ room_temp_c: '', hand: 'left', fingers: 'index + middle, medial phalanges', electrodes_attached_utc: '', notes: '' })
const n = ref(10)
const stabilize = ref(300)
interface Result { trial_id: string; state: string; reason: string | null; prediction?: string; outcome?: string; hit?: boolean }
interface Series {
  running: boolean; session_id: string | null; phase: string; n: number; attempts: number; revealed: number
  seconds_left: number; message: string; stimulus: { id?: string; n: number; outcome: string; variant?: number; text?: string; kind?: string } | null; stimulus_s: number
  probe: { variant: number; response_peak_us: number | null; responsive: boolean } | null
  results: Result[]; stabilization_us: number[]
  test_segments: (Segment & { stimulus: string })[]
  lotto: (LottoSession & { test?: undefined }) | { test: true; items: { kind: string; value: number; score: number | null; rise?: number | null }[]; irritants?: Irritant[] } | null
}
const series = ref<Series | null>(null)
let poll: number | undefined
// Created on the Start click so the browser allows sound later in the block.
const audio = ref<AudioContext | null>(null)
function ensureAudio(): void {
  if (!audio.value) audio.value = new AudioContext()
  void audio.value.resume()
}
function startPolling(): void {
  window.clearInterval(poll)
  poll = window.setInterval(() => void refreshSeries(), 250)
}

async function loadSessions(): Promise<void> {
  sessions.value = await api.get<Session[]>('/api/sessions')
  const open = sessions.value.find((s) => s.closed_seq === null && s.provenance === status.value?.provenance && s.protocol_id === status.value?.protocol.id)
  // a training session is closed automatically after its sitting
  if (sessions.value.find((s) => s.id === sessionId.value)?.closed_seq != null) sessionId.value = ''
  if (!sessionId.value && open) sessionId.value = open.id
}
const newSession = () =>
  guard(async () => {
    const s = await api.post<Session>('/api/sessions', { phase: phase.value, conditions: conditions.value })
    sessionId.value = s.id
    await loadSessions()
  })
const closeSession = () =>
  guard(async () => {
    if (!confirm('Close this session? No further trials can be added.')) return
    await api.post(`/api/sessions/${sessionId.value}/close`)
    sessionId.value = ''
    await loadSessions()
  })
async function refreshSeries(): Promise<void> {
  series.value = await api.get<Series>('/api/series')
  if (series.value && !series.value.running) {
    window.clearInterval(poll)
    poll = undefined
    await loadSessions()
    if (lottoRunning.value) await loadLotto()
    if (kenoRunning.value) await loadKeno()
  }
}
const startSeries = () =>
  guard(async () => {
    ensureAudio()
    if (!sessionId.value) {
      // training: each sitting gets its own session
      const s = await api.post<Session>('/api/sessions', { phase: 'training', conditions: conditions.value })
      sessionId.value = s.id
    }
    series.value = await api.post<Series>('/api/series', { session_id: sessionId.value, n: n.value, stabilize_s: stabilize.value })
    startPolling()
  })
const stopSeries = () => guard(async () => { await api.post('/api/series/stop') })
// Short technical run on the real device: own 'validation' session, never used for training or statistics.
const debugRun = () =>
  guard(async () => {
    ensureAudio()
    const s = await api.post<Session>('/api/sessions', { phase: 'validation', conditions: { ...conditions.value, notes: 'debug run' } })
    series.value = await api.post<Series>('/api/series', { session_id: s.id, n: 3, stabilize_s: 30, debug: true })
    startPolling()
  })
// Stimulus test (Laboratory): fixed RED, BLACK, RED; not an experiment, nothing is analysed.
const testRunning = ref(false)
const stimulusTest = () =>
  guard(async () => {
    ensureAudio()
    series.value = await api.post<Series>('/api/lab/stimulus-test')
    testRunning.value = true
    startPolling()
  })
const testMarkers = computed(() =>
  (series.value?.test_segments ?? [])
    .filter((s) => s.stimulus)
    .map((s) => ({ t: s.t_offset_s, color: s.stimulus === 'RED' ? '#dc2626' : '#111827', label: s.stimulus })),
)
// ---------------------------------------------------------------- Lotto 6aus49
interface Ticket { numbers: number[]; superzahl: number | null }
interface Irritant { variant: number; rise: number | null; change: number | null }
const IRRITANT_NAMES = ['buzz', 'alarm beeps', 'crash']
const meanRise = (xs: Irritant[] | undefined) => {
  const v = (xs ?? []).map((x) => x.rise).filter((r): r is number => r != null)
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null
}
interface LottoResult {
  drawn: number[]; superzahl: number; hits: Record<string, { numbers: number[]; superzahl: boolean }>
  expected_hits_random: number; mean_score_drawn: number | null; mean_score_other: number | null
  auc_drawn_vs_other: number | null; ranks_of_drawn: Record<string, number>
  auc_rise_drawn_vs_other?: number | null; ranks_by_rise?: Record<string, number>; explicit_rise_drawn?: number; explicit_rise_all?: number
}
interface LottoSession {
  id: string; draw_date: string; provenance: string; order: { kind: string; value: number }[]; scores: (number | null)[]
  tickets: Record<string, Ticket>; commit: { seq: number; utc: string; event_hash: string; chain_hash: string }
  ties?: { explicit_rises: number; items: number; A_strong_random_places: number; B_weak_random_places: number; D_rise_random_places?: number; F_after_random_places?: number; G_hold_random_places?: number; H_complex_random_places?: number; I_stump_random_places?: number; J_next_random_places?: number }
  irritants?: Irritant[]; rises?: (number | null)[]
  result: LottoResult | null
}
function nextDraw(): string {
  // next Wednesday or Saturday (today counts until the draw)
  const d = new Date()
  for (let i = 0; i < 7; i++) {
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate() + i)
    const cut = x.getDay() === 3 ? 18 : 19
    if ((x.getDay() === 3 || x.getDay() === 6) && (i > 0 || d.getHours() < cut)) {
      return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`
    }
  }
  return ''
}
const drawDate = ref(nextDraw())
const lottoStab = ref(300)
const lottoIrritants = ref(false)
const lottoSessions = ref<LottoSession[]>([])
const lottoRunning = ref(false)
const resultInput = ref<Record<string, { numbers: string; superzahl: string }>>({})
const TICKET_NAMES: Record<string, string> = {
  A_strong: 'A — strongest level change', B_weak: 'B — weakest level change',
  C_random: 'C — random control (not bought)', D_rise: 'D — strongest skin rises ("excited")',
  F_after: 'F — delayed rise after the ball', G_hold: 'G — level holds ("stump", dropped in lotto-p4)',
  H_complex: 'H — complex: calm before, response after',
  I_stump: 'I — stump, then response after',
  J_next: 'J — calm before the winner (next ball)',
}
const loadLotto = async () => {
  lottoSessions.value = await api.get<LottoSession[]>('/api/lotto')
  for (const s of lottoSessions.value) resultInput.value[s.id] ??= { numbers: '', superzahl: '' }
}
const startLotto = () =>
  guard(async () => {
    ensureAudio()
    kenoRunning.value = false
    series.value = await api.post<Series>('/api/lotto', { draw_date: drawDate.value, stabilize_s: lottoStab.value, irritants: lottoIrritants.value })
    lottoRunning.value = true
    startPolling()
  })
// Test run: 2 min stabilization, 3 numbers + 2 Superzahl digits, nothing committed.
const startLottoTest = () =>
  guard(async () => {
    ensureAudio()
    kenoRunning.value = false
    series.value = await api.post<Series>('/api/lotto', { draw_date: drawDate.value || '2000-01-01', stabilize_s: 120, test: true, irritants: lottoIrritants.value })
    lottoRunning.value = true
    startPolling()
  })
const lottoTest = computed(() => (series.value?.lotto?.test ? series.value.lotto.items : null))
const saveResult = (s: LottoSession) =>
  guard(async () => {
    const inp = resultInput.value[s.id] ?? { numbers: '', superzahl: '' }
    const numbers = inp.numbers.split(/[\s,;]+/).filter(Boolean).map(Number)
    await api.post(`/api/lotto/${s.id}/result`, { numbers, superzahl: Number(inp.superzahl) })
    await loadLotto()
  })
function scoreOf(s: LottoSession, n: number): number | null {
  const i = s.order.findIndex((it) => it.kind === 'n' && it.value === n)
  return i < 0 ? null : (s.scores[i] ?? null)
}
// bar height: position of the score between the session minimum and maximum (scores can be < 0)
function barPct(s: LottoSession, n: number): number {
  const v = scoreOf(s, n)
  const all = s.scores.filter((x): x is number => x != null)
  if (v == null || !all.length) return 0
  const lo = Math.min(...all), hi = Math.max(...all)
  return hi > lo ? ((v - lo) / (hi - lo)) * 100 : 50
}
// ---------------------------------------------------------------- KENO (20 aus 70, daily 19:10)
interface KenoRule { types: Record<string, { hits: number; payout: number }>; mean_percentile: number | null; in_top10: number; in_top20: number; ranks: number[] }
interface KenoResult { drawn: number[]; rules: Record<string, KenoRule>; expected_hits: Record<string, number>; expected_top20: number }
interface KenoSession {
  id: string; draw_date: string; provenance: string; rankings: Record<string, number[]>; explicit_rises: number
  commit: { seq: number; utc: string; chain_hash: string }; result: KenoResult | null
}
const KENO_RULES: Record<string, string> = {
  J_next: 'J — calm before the winner (next ball)',
  I_stump: 'I — stump, then response after',
  H_complex: 'H — calm before, response after', F_after: 'F — delayed rise after the ball',
  D_rise: 'D — strongest skin rise', A_strong: 'A — strongest level change',
  B_weak: 'B — weakest level change', C_random: 'C — random control',
}
const KENO_TYPES = [2, 3, 4, 5, 6, 7, 8, 9, 10]
function nextKeno(): string {
  const d = new Date()
  if (d.getHours() * 60 + d.getMinutes() >= 18 * 60 + 50) d.setDate(d.getDate() + 1) // Sachsen online cut-off 18:50
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const kenoDate = ref(nextKeno())
const kenoStab = ref(300)
const kenoRunning = ref(false)
const kenoSessions = ref<KenoSession[]>([])
const kenoInput = ref<Record<string, string>>({})
const kenoView = ref<Record<string, string>>({})
const loadKeno = async () => {
  kenoSessions.value = await api.get<KenoSession[]>('/api/keno')
  for (const s of kenoSessions.value) {
    kenoInput.value[s.id] ??= ''
    kenoView.value[s.id] ??= 'H_complex'
  }
}
const startKeno = (test: boolean) =>
  guard(async () => {
    ensureAudio()
    lottoRunning.value = false
    series.value = await api.post<Series>('/api/keno', { draw_date: kenoDate.value, stabilize_s: test ? 120 : kenoStab.value, test })
    kenoRunning.value = true
    startPolling()
  })
const saveKeno = (s: KenoSession) =>
  guard(async () => {
    const numbers = (kenoInput.value[s.id] ?? '').split(/[\s,;]+/).filter(Boolean).map(Number)
    await api.post(`/api/keno/${s.id}/result`, { numbers })
    await loadKeno()
  })
const kenoRank = (s: KenoSession, n: number) => (s.rankings[kenoView.value[s.id] ?? 'H_complex'] ?? []).indexOf(n) + 1
const kenoTest = computed(() => (kenoRunning.value && series.value?.lotto?.test ? series.value.lotto.items : null))
const currentSession = computed(() => sessions.value.find((s) => s.id === sessionId.value))
const label = (v?: string) => (v === 'RED' ? '◆ RED' : v === 'BLACK' ? '■ BLACK' : '')

// ---------------------------------------------------------------- Research
interface Group { n: number; hits: number; hit_rate: number | null; ci95: [number, number]; attempts: number; void: number; interrupted: number; status: string; p_value: number | null }
interface TrialRow { id: string; idx: number; state: string; phase: string; provenance: string; protocol_id: string; created_utc: string; prediction: string | null; outcome: string | null; hit: number | null; void_reason: string | null; interruption_reason: string | null }
interface Signal { samples: number[]; baseline_n: number; window_n: number; qc: { reasons?: string[]; metrics?: Record<string, number> } | null }
const research = ref<{ protocol: string; groups: Record<string, Group>; trials: TrialRow[] } | null>(null)
interface CompareRow { model: string; family: string; status: string; n: number; hits: number; hit_rate: number | null; ci95: [number, number]; cumulative: number[] }
const comparison = ref<{ n_trials: number; provenance: string; models: CompareRow[]; baselines: CompareRow[] } | null>(null)
const COLORS = ['#0f766e', '#7c3aed', '#b45309', '#0369a1', '#be123c']
const rateLines = computed(() => {
  if (!comparison.value) return []
  const models = comparison.value.models.map((m, i) => ({ name: m.model, values: m.cumulative, color: COLORS[i % COLORS.length] ?? '#0f766e' }))
  const base = comparison.value.baselines.slice(0, 2).map((b) => ({ name: b.model, values: b.cumulative, color: '#94a3b8' }))
  return [...models, ...base]
})
interface Response {
  step_s: number; pre: Record<string, number[]>; post: Record<string, number[]>
  n_pre: Record<string, number>; n_post: Record<string, number>; post_peak_mean: Record<string, number | null>
  expectation: Record<string, { n: number; mean_delta_scl_us: number | null }>
}
const response = ref<Response | null>(null)
const pairLines = (src: Record<string, number[]>) => [
  { name: 'before RED', values: src.RED ?? [], color: '#dc2626' },
  { name: 'before BLACK', values: src.BLACK ?? [], color: '#111827' },
]
const selected = ref<{ id: string; signal: Signal } | null>(null)
const loadResearch = () =>
  guard(async () => {
    research.value = await api.get('/api/research')
    comparison.value = await api.get('/api/research/models')
    response.value = await api.get('/api/research/response')
  })
const showSignal = (id: string) => guard(async () => { selected.value = { id, signal: await api.get<Signal>(`/api/trials/${id}/signal`) } })

// ---------------------------------------------------------------- AI Studio
const models = ref<{ active: string | null; models: Model[] }>({ active: null, models: [] })
const aiData = ref<{ usable: number; usable_red: number; open_sessions: number; minimum: number; features: string } | null>(null)
const shownModel = ref<Model | null>(null)
const loadModels = () =>
  guard(async () => {
    models.value = await api.get('/api/ai/models')
    aiData.value = await api.get('/api/ai/data')
    shownModel.value = models.value.models.find((m) => m.id === shownModel.value?.id) ?? models.value.models.at(-1) ?? null
  })
const trainModel = () =>
  guard(async () => {
    const m = await api.post<Model>('/api/ai/train')
    await loadModels()
    shownModel.value = models.value.models.find((x) => x.id === m.id) ?? null
  })
const cvAcc = (m: Model) => (m.artifact.training && m.artifact.training.cv_tested ? m.artifact.training.cv_hits / m.artifact.training.cv_tested : null)
const activate = (id: string) => guard(async () => { await api.post(`/api/ai/models/${id}/activate`); await loadModels(); await loadStatus() })
const freeze = (id: string) =>
  guard(async () => {
    if (!confirm('Freeze this model? A frozen model can never be changed.')) return
    await api.post(`/api/ai/models/${id}/freeze`)
    await loadModels()
    await loadStatus()
  })
const lockProtocol = () =>
  guard(async () => {
    if (!confirm('Lock protocol eda-p1? Its values can then never change. Required before the confirmatory series.')) return
    await api.post('/api/protocol/lock')
    await loadStatus()
  })

function open(t: Tab): void {
  tab.value = t
  if (t === 'Experiment') void guard(async () => { await loadSessions(); await refreshSeries() })
  if (t === 'Research') void loadResearch()
  if (t === 'Lotto') void guard(loadLotto)
  if (t === 'KENO') void guard(loadKeno)
  if (t === 'AI Studio') void loadModels()
  if (t === 'Laboratory') void guard(loadDevice)
}
onMounted(() => guard(async () => { await loadStatus(); await loadDevice() }))
onUnmounted(() => { window.clearInterval(poll); window.clearInterval(timer) })
</script>

<template>
  <div class="app">
    <StimulusOverlay :stimulus="series?.stimulus ?? null" :seconds="series?.stimulus_s ?? 2" :audio="audio" />
  <LottoStage
    v-if="(lottoRunning || kenoRunning) && series?.running && series.phase === 'stimulus'"
    :stimulus="series.stimulus" :seconds="series.stimulus_s" :audio="audio"
    :draw-date="kenoRunning ? kenoDate : drawDate" :shown="series.attempts" :total="series.n"
    :title="kenoRunning ? 'KENO 20 aus 70' : 'LOTTO 6 aus 49'" :game="kenoRunning ? 'keno' : 'lotto'"
  />
    <header>
      <strong>Intuition Lab</strong>
      <span class="chip" :class="status?.provenance">{{ status?.provenance === 'esp32' ? 'REAL ESP32' : 'SIMULATED' }}</span>
      <span class="muted">protocol {{ status?.protocol.id }} ({{ status?.protocol.locked ? 'locked' : 'provisional' }}) · model {{ status?.active_model?.family }} {{ status?.active_model?.status }}</span>
      <nav>
        <button v-for="t in tabs" :key="t" :class="{ active: tab === t }" @click="open(t)">{{ t }}</button>
      </nav>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>

    <!-- Laboratory -->
    <section v-if="tab === 'Laboratory'">
      <h2>Laboratory</h2>
      <div class="panel">
        <h3>Device</h3>
        <div class="row">
          <label>Source
            <select v-model="devSource">
              <option value="esp32">ESP32 GSR (real)</option>
              <option value="simulated">Simulation</option>
            </select>
          </label>
          <label v-if="devSource === 'esp32'">ESP32 address <input v-model="devHost" size="16" placeholder="IP from serial console"></label>
          <button class="primary" :disabled="busy" @click="connect">Connect</button>
          <button :disabled="busy" @click="testDevice">Test connection</button>
        </div>
        <p v-if="devTest && devTest.ok" class="ok">
          Connected ({{ dev?.provenance === 'esp32' ? 'real ESP32' : 'simulation' }}): {{ devTest.rows }} samples in the test capture, {{ devTest.rate_hz?.toFixed(1) }} Hz, marker {{ ((devTest.nonce_fraction ?? 0) * 100).toFixed(0) }} %,
          level {{ devTest.mean_us?.toFixed(2) }} µS — {{ devTest.contact ? 'electrode contact detected' : 'no electrode contact (put the fingers in)' }}
        </p>
        <p v-else-if="devTest" class="error">Not connected: {{ devTest.error }} {{ devTest.hint ?? '' }}</p>
      </div>
      <div class="row">
        <label>Hands-off delay, s <input v-model.number="delay" type="number" min="0" max="600" step="10"></label>
        <label>Duration, s <input v-model.number="seconds" type="number" min="1" max="300" step="10"></label>
        <button class="primary" :disabled="busy" @click="record">{{ busy ? 'Recording…' : 'Record' }}</button>
      </div>
      <p class="muted">Click, then take both hands off the keyboard and mouse. Recording starts after the delay (3 short beeps) and ends with a long beep. Red bands are short download gaps between 10 s captures.</p>
      <p v-if="busy && countdown > 0" class="countdown">Recording starts in {{ countdown }} s — keep still</p>
      <p v-else-if="busy" class="countdown">Recording… keep still until the long beep</p>
      <template v-if="recording">
        <SignalChart :segments="recording.segments" unit="µS" />
        <p class="muted">{{ recording.summary.n }} samples · {{ recording.summary.min?.toFixed(2) }}–{{ recording.summary.max?.toFixed(2) }} µS · mean {{ recording.summary.mean?.toFixed(2) }} µS (approximate, uncalibrated)</p>
      </template>

      <div class="panel">
        <h3>Stimulus test</h3>
        <p class="muted">Checks that the stimuli evoke a GSR response. Fixed order RED, BLACK, RED (not random, not an experiment, never analysed). About 2.5 min: 60 s settling, then 100 s of recording; the stimuli appear about 33 s apart (vertical marks on the chart). Take your hands off the keyboard and mouse after clicking; the long beep marks the end.</p>
        <div class="row">
          <button class="primary" :disabled="busy || !!series?.running" @click="stimulusTest">Stimulus test</button>
          <button v-if="testRunning && series?.running" @click="stopSeries">Stop</button>
        </div>
        <p v-if="testRunning && series?.running" class="countdown">{{ series.message }}<template v-if="series.seconds_left > 0"> · {{ Math.ceil(series.seconds_left) }} s</template></p>
        <template v-if="testRunning && series && !series.running">
          <p :class="series.phase === 'error' ? 'error' : 'muted'">{{ series.message }}</p>
          <SignalChart v-if="series.test_segments.length" :segments="series.test_segments" :markers="testMarkers" unit="µS" />
        </template>
      </div>
    </section>

    <!-- Lotto -->
    <section v-if="tab === 'Lotto'">
      <h2>Lotto 6aus49 — skin response to each number</h2>
      <div class="panel">
        <p class="muted">After stabilization every number 1–49 and every Superzahl 0–9 rolls in once, in random order. Each ball: 10 s "relax", then the ball stays for 10 s while the response is recorded (about 22 min for all 59). Just look and ask yourself: will this ball win? Do not choose. Ticket A = the 6 numbers with the strongest skin response, B = the 6 weakest, C = a random control. Tickets are committed with a hash before the draw. Exploratory: one draw says nothing, the filter is tuned over many draws.</p>
        <div class="row">
          <label>Draw date <input v-model="drawDate" type="date"></label>
          <label>Stabilization
            <select v-model.number="lottoStab">
              <option :value="300">5 min</option>
              <option :value="600">10 min</option>
              <option :value="60">1 min (test)</option>
            </select>
          </label>
          <button class="primary big" :disabled="busy || !!series?.running || !drawDate" @click="startLotto">Start lotto session</button>
          <label><input v-model="lottoIrritants" type="checkbox"> Irritants (6 per session, 1 in the test)</label>
          <button :disabled="busy || !!series?.running" @click="startLottoTest">Test run (2 min + 5 balls, about 4 min)</button>
        </div>
        <template v-if="lottoTest && !series?.running">
          <p>Test run — skin response per number (nothing committed):</p>
          <table>
            <thead><tr><th>Shown</th><th>Beyond drift, µS</th><th>Visible rise, µS</th></tr></thead>
            <tbody>
              <tr v-for="(it, i) in lottoTest" :key="i">
                <td>{{ it.kind === 's' ? `Superzahl ${it.value}` : it.value }}</td>
                <td class="mono">{{ it.score != null ? (it.score >= 0 ? '+' : '') + it.score.toFixed(3) : 'no data' }}</td>
                <td class="mono">{{ it.rise?.toFixed(3) ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
          <p v-for="(x, i) in series?.lotto?.test ? (series.lotto.irritants ?? []) : []" :key="`x${i}`">
            Irritant ({{ IRRITANT_NAMES[x.variant] }}): visible rise {{ x.rise?.toFixed(3) ?? '—' }} µS — the reference for how strongly the body reacts today.
          </p>
          <p :class="lottoTest.every((it) => it.score != null) ? 'ok' : 'error'">
            {{ lottoTest.every((it) => it.score != null) ? 'Recording works: every number has a measurement. Responses of 0.05 µS and more are visible rises.' : 'Some numbers have no measurement — tell Kiro before the real session.' }}
          </p>
        </template>
        <template v-if="lottoRunning && series?.running">
          <p class="countdown">{{ series.message }}<template v-if="series.phase === 'stimulus'"> · item {{ series.attempts }} / {{ series.n }}</template><template v-else-if="series.seconds_left > 0"> · {{ Math.ceil(series.seconds_left) }} s</template></p>
          <SignalChart v-if="series.phase === 'stabilizing' && series.stabilization_us.length > 50" :samples="series.stabilization_us" unit="µS" :height="160" />
          <button :disabled="busy" @click="stopSeries">Stop (nothing is committed)</button>
        </template>
        <p v-else-if="lottoRunning && series && !series.running" :class="series.phase === 'error' ? 'error' : 'ok'">{{ series.message }}</p>
      </div>

      <div v-for="s in lottoSessions" :key="s.id" class="panel">
        <h3>Draw {{ s.draw_date }} · {{ s.provenance }} · committed {{ new Date(s.commit.utc).toLocaleString() }}</h3>
        <p class="mono">chain hash {{ s.commit.chain_hash }} (event {{ s.commit.seq }})</p>
        <table>
          <thead><tr><th>Ticket</th><th>Numbers</th><th>Superzahl</th><th v-if="s.result">Hits</th></tr></thead>
          <tbody>
            <tr v-for="(t, name) in s.tickets" :key="name">
              <td>{{ TICKET_NAMES[name] ?? name }}</td>
              <td class="mono">{{ t.numbers.join('  ') }}</td>
              <td class="mono">{{ t.superzahl ?? '—' }}</td>
              <td v-if="s.result">{{ s.result.hits[name]?.numbers.length ?? 0 }} of 6{{ s.result.hits[name]?.superzahl ? ' + Superzahl' : '' }}<template v-if="s.result.hits[name]?.numbers.length"> ({{ s.result.hits[name]?.numbers.join(', ') }})</template></td>
            </tr>
          </tbody>
        </table>
        <div class="lotto-grid" role="list" aria-label="Skin response per number">
          <div v-for="n in 49" :key="n" role="listitem" class="cell" :class="{ drawn: s.result?.drawn.includes(n) }" :title="`${n}: ${scoreOf(s, n)?.toFixed(3) ?? '—'} µS`">
            <span>{{ n }}</span>
            <i :style="{ height: `${barPct(s, n)}%` }" />
          </div>
        </div>
        <p class="muted">Bar = skin response to the number beyond the general drift (level 1.5–4.5 s after it appeared vs. at onset, minus the session median). Green frame = drawn number.</p>
        <p v-if="s.irritants?.length">
          Irritants (reference response): mean visible rise {{ meanRise(s.irritants)?.toFixed(3) ?? '—' }} µS over {{ s.irritants.length }} —
          {{ s.irritants.map((x) => `${IRRITANT_NAMES[x.variant]} ${x.rise?.toFixed(3) ?? '—'}`).join(', ') }}.
          Numbers: mean visible rise {{ s.rises ? (s.rises.filter((r): r is number => r != null).reduce((a, b) => a + b, 0) / Math.max(1, s.rises.filter((r) => r != null).length)).toFixed(3) : '—' }} µS.
        </p>
        <p v-if="s.ties" :class="s.ties.explicit_rises ? 'muted' : 'error'">
          Explicit rises (≥ 0.05 µS): {{ s.ties.explicit_rises }} of {{ s.ties.items }}.
          Places decided by the random tie-break: ticket A {{ s.ties.A_strong_random_places }} of 6, ticket B {{ s.ties.B_weak_random_places }} of 6<template v-if="s.ties.D_rise_random_places != null">, ticket D {{ s.ties.D_rise_random_places }} of 6</template><template v-if="s.ties.F_after_random_places != null">, F {{ s.ties.F_after_random_places }} of 6</template><template v-if="s.ties.H_complex_random_places != null">, H {{ s.ties.H_complex_random_places }} of 6</template><template v-if="s.ties.I_stump_random_places != null">, I {{ s.ties.I_stump_random_places }} of 6</template><template v-if="s.ties.J_next_random_places != null">, J {{ s.ties.J_next_random_places }} of 6</template>.
        </p>
        <template v-if="s.result">
          <p>Drawn {{ s.result.drawn.join(', ') }} · Superzahl {{ s.result.superzahl }}. Random expectation {{ s.result.expected_hits_random }} hits per ticket.
            Response to drawn numbers {{ s.result.mean_score_drawn?.toFixed(3) ?? '—' }} µS vs others {{ s.result.mean_score_other?.toFixed(3) ?? '—' }} µS ·
            AUC {{ s.result.auc_drawn_vs_other ?? '—' }} (0.5 = no difference, above = drawn numbers responded more, below = less) ·
            ranks of drawn numbers (1 = strongest of 49): {{ Object.entries(s.result.ranks_of_drawn).map(([n, r]) => `${n}→${r}`).join(', ') }}</p>
          <p v-if="s.result.ranks_by_rise">By visible skin rise: drawn numbers with an explicit rise {{ s.result.explicit_rise_drawn }} of 6 (all numbers: {{ s.result.explicit_rise_all }} of 49) ·
            AUC {{ s.result.auc_rise_drawn_vs_other ?? '—' }} · ranks {{ Object.entries(s.result.ranks_by_rise).map(([n, r]) => `${n}→${r}`).join(', ') }}</p>
        </template>
        <div v-else class="row">
          <label>Drawn numbers <input v-model="resultInput[s.id]!.numbers" size="22" placeholder="e.g. 3 11 19 27 38 45"></label>
          <label>Superzahl <input v-model="resultInput[s.id]!.superzahl" size="2"></label>
          <button :disabled="busy" @click="saveResult(s)">Save official result</button>
        </div>
      </div>
    </section>

    <!-- KENO -->
    <section v-if="tab === 'KENO'">
      <h2>KENO 20 aus 70 — skin response to each number</h2>
      <div class="panel">
        <p class="muted">Daily draw 19:10 (Sachsen online until 18:50). All 70 numbers roll in once, in random order: 10 s "relax", then the ball for 10 s (about 30 min with stabilization). Every rule ranks all 70 numbers; the ticket for KENO type k is the first k numbers of a ranking, so every type 2–10 and every rule is committed with a hash before the draw. You choose later which one to play.</p>
        <div class="row">
          <label>Draw date <input v-model="kenoDate" type="date"></label>
          <label>Stabilization
            <select v-model.number="kenoStab">
              <option :value="180">3 min</option>
              <option :value="300">5 min</option>
              <option :value="600">10 min</option>
            </select>
          </label>
          <button class="primary big" :disabled="busy || !!series?.running || !kenoDate" @click="startKeno(false)">Start KENO session</button>
          <button :disabled="busy || !!series?.running" @click="startKeno(true)">Test run (2 min + 5 balls)</button>
        </div>
        <template v-if="kenoRunning && series?.running">
          <p class="countdown">{{ series.message }}<template v-if="series.phase === 'stimulus'"> · ball {{ series.attempts }} / {{ series.n }}</template><template v-else-if="series.seconds_left > 0"> · {{ Math.ceil(series.seconds_left) }} s</template></p>
          <SignalChart v-if="series.phase === 'stabilizing' && series.stabilization_us.length > 50" :samples="series.stabilization_us" unit="µS" :height="160" />
          <button :disabled="busy" @click="stopSeries">Stop (nothing is committed)</button>
        </template>
        <p v-else-if="kenoRunning && series && !series.running" :class="series.phase === 'error' ? 'error' : 'ok'">{{ series.message }}</p>
        <table v-if="kenoTest && !series?.running">
          <thead><tr><th>Ball</th><th>Beyond drift, µS</th><th>Visible rise, µS</th></tr></thead>
          <tbody><tr v-for="(it, i) in kenoTest" :key="i"><td>{{ it.value }}</td><td class="mono">{{ it.score?.toFixed(3) ?? 'no data' }}</td><td class="mono">{{ it.rise?.toFixed(3) ?? '—' }}</td></tr></tbody>
        </table>
      </div>

      <div v-for="s in kenoSessions" :key="s.id" class="panel">
        <h3>Draw {{ s.draw_date }} · {{ s.provenance }} · committed {{ new Date(s.commit.utc).toLocaleString() }} · explicit rises {{ s.explicit_rises }} of 70</h3>
        <p class="mono">chain hash {{ s.commit.chain_hash }} (event {{ s.commit.seq }})</p>
        <table>
          <thead><tr><th>Rule</th><th>Type 2</th><th>Type 3</th><th>Type 4</th><th>Type 10 (first 10 of the ranking)</th></tr></thead>
          <tbody>
            <tr v-for="(name, rule) in KENO_RULES" :key="rule">
              <td>{{ name }}</td>
              <td class="mono">{{ s.rankings[rule]?.slice(0, 2).join(' ') }}</td>
              <td class="mono">{{ s.rankings[rule]?.slice(0, 3).join(' ') }}</td>
              <td class="mono">{{ s.rankings[rule]?.slice(0, 4).join(' ') }}</td>
              <td class="mono">{{ s.rankings[rule]?.slice(0, 10).join(' ') }}</td>
            </tr>
          </tbody>
        </table>
        <template v-if="s.result">
          <p>Drawn: <span class="mono">{{ s.result.drawn.join(' ') }}</span></p>
          <table>
            <thead><tr><th>Rule</th><th v-for="k in KENO_TYPES" :key="k">T{{ k }}</th><th>Drawn in top 20 (chance {{ s.result.expected_top20 }})</th><th>Mean percentile (0.5 = chance)</th></tr></thead>
            <tbody>
              <tr v-for="(name, rule) in KENO_RULES" :key="rule">
                <td>{{ name }}</td>
                <td v-for="k in KENO_TYPES" :key="k" class="mono" :class="{ win: (s.result.rules[rule]?.types[k]?.payout ?? 0) > 0 }">
                  {{ s.result.rules[rule]?.types[k]?.hits }}/{{ k }}<template v-if="(s.result.rules[rule]?.types[k]?.payout ?? 0) > 0"> · {{ s.result.rules[rule]?.types[k]?.payout }} €</template>
                </td>
                <td class="mono">{{ s.result.rules[rule]?.in_top20 }}</td>
                <td class="mono">{{ s.result.rules[rule]?.mean_percentile?.toFixed(2) }}</td>
              </tr>
            </tbody>
          </table>
          <p class="muted">Hits/marked per KENO type, prize per 1 € stake (highlighted). Random expectation: {{ KENO_TYPES.map((k) => `T${k} ${s.result!.expected_hits[k]}`).join(', ') }} hits.</p>
        </template>
        <div v-else class="row">
          <label>20 drawn numbers <input v-model="kenoInput[s.id]" size="60" placeholder="e.g. 3 7 11 …"></label>
          <button :disabled="busy" @click="saveKeno(s)">Save official result</button>
        </div>
        <div class="row">
          <label>Grid by rule
            <select v-model="kenoView[s.id]"><option v-for="(name, rule) in KENO_RULES" :key="rule" :value="rule">{{ name }}</option></select>
          </label>
        </div>
        <div class="lotto-grid keno" role="list" aria-label="Rank of each number">
          <div v-for="n in 70" :key="n" role="listitem" class="cell" :class="{ drawn: s.result?.drawn.includes(n) }" :title="`${n}: rank ${kenoRank(s, n)} of 70`">
            <span>{{ n }}</span>
            <i :style="{ height: `${((70 - kenoRank(s, n)) / 69) * 100}%` }" />
          </div>
        </div>
        <p class="muted">Bar = position in the selected ranking (tall = near the top). Green frame = drawn number.</p>
      </div>
    </section>

    <!-- Experiment -->
    <section v-if="tab === 'Experiment'">
      <h2>Experiment — automatic series (protocol {{ status?.protocol.id }})</h2>

      <div v-if="!series?.running" class="panel debug">
        <div class="row">
          <button class="primary" :disabled="busy" @click="debugRun">Quick debug run</button>
          <span class="muted">3 trials, 30 s stabilization, 10–15 s pauses — about 1.5 min. Checks the whole chain on the real device. Saved as a separate 'validation' session; never used for training or statistics.</span>
        </div>
      </div>

      <div v-if="!series?.running" class="panel">
        <div class="row">
          <select v-model="sessionId" aria-label="Session">
            <option value="" disabled>Select session</option>
            <option v-for="s in sessions.filter((x) => x.phase !== 'validation')" :key="s.id" :value="s.id" :disabled="s.closed_seq !== null || s.protocol_id !== status?.protocol.id">
              {{ s.phase }} · {{ s.provenance }} · {{ s.protocol_id }} · {{ s.revealed }}/{{ s.target_revealed ?? '∞' }} revealed · {{ s.attempts }} attempts {{ s.closed_seq !== null ? '(closed)' : '' }}
            </option>
          </select>
          <button v-if="sessionId" :disabled="busy" @click="closeSession">Close session</button>
        </div>
        <details>
          <summary>New session</summary>
          <div class="row">
            <select v-model="phase" aria-label="Phase">
              <option value="training">training (exploratory)</option>
              <option value="confirmatory">confirmatory (locked protocol, frozen model, ESP32)</option>
            </select>
            <label>Room °C <input v-model="conditions.room_temp_c" size="4"></label>
            <label>Hand <select v-model="conditions.hand"><option>left</option><option>right</option></select></label>
            <label>Fingers <input v-model="conditions.fingers" size="28"></label>
            <label>Electrodes on at (UTC) <input v-model="conditions.electrodes_attached_utc" size="10" placeholder="hh:mm"></label>
            <button :disabled="busy" @click="newSession">Create</button>
          </div>
        </details>
        <div class="row">
          <label>Trials in sitting
            <select v-model.number="n">
              <option :value="5">5 (about 4 min)</option>
              <option :value="10">10 (about 8 min)</option>
            </select>
          </label>
          <label>Stabilization
            <select v-model.number="stabilize">
              <option :value="300">5 min (start of sitting)</option>
              <option :value="600">10 min</option>
              <option :value="180">3 min (after a break)</option>
              <option :value="0">none</option>
            </select>
          </label>
          <button class="primary big" :disabled="busy" @click="startSeries">{{ sessionId ? 'Start sitting' : 'Start training sitting' }}</button>
        </div>
        <p class="muted">Short sittings (5–10 trials, at most 2 a day) against fatigue and habituation. Training: each sitting is its own session and is closed automatically at the end. Confirmatory: one session continues over several days until 100 revealed trials are reached.</p>
        <p class="muted">After clicking, keep both hands still for the whole block. Each trial: wait {{ status?.iti_s[0] }}–{{ status?.iti_s[1] }} s (random) → record {{ status?.window_s }} s → AI prediction committed (hidden from you) → random choice → one full-screen stimulus for 2 s: <b>RED</b> = red flash with a harsh sound, <b>BLACK</b> = calm dark screen. Your response is recorded for 11 s. Predictions and hits are shown after the block. Set the laptop volume to about 70 %.</p>
      </div>

      <div v-if="series && series.phase !== 'idle'" class="participant" :class="series.phase">
        <p class="progress">Trial {{ Math.min(series.attempts + (series.phase === 'capturing' ? 1 : 0), series.n) }} / {{ series.n }} · revealed {{ series.revealed }}</p>
        <p class="message">{{ series.message }}</p>
        <p v-if="series.seconds_left > 0 && series.phase !== 'stimulus'" class="countdown">{{ Math.ceil(series.seconds_left) }} s</p>
        <SignalChart v-if="series.phase === 'stabilizing' && series.stabilization_us.length > 50" :samples="series.stabilization_us" unit="µS" :height="160" />
        <p v-if="series.probe && !series.running" :class="series.probe.responsive ? 'ok' : 'error'">
          Responsiveness check (first RED, not a trial): rise {{ series.probe.response_peak_us?.toFixed(3) ?? '—' }} µS —
          {{ series.probe.responsive ? 'the stimulus evokes a response' : 'no response (check electrode contact; habituation possible)' }}
        </p>
        <button v-if="series.running" :disabled="busy" @click="stopSeries">Stop after current trial</button>
        <table v-if="!series.running && series.results.length">
          <thead><tr><th>#</th><th>State</th><th>Prediction</th><th>Outcome</th><th>Hit</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in series.results" :key="r.trial_id">
              <td>{{ i + 1 }}</td><td>{{ r.state }} {{ r.reason ?? '' }}</td><td>{{ label(r.prediction) }}</td><td>{{ label(r.outcome) }}</td><td>{{ r.hit == null ? '' : r.hit ? '✓' : '✗' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="muted">Expected hit rate under H0: 50 %. Current session: {{ currentSession?.phase ?? '—' }}.</p>
    </section>

    <!-- Research -->
    <section v-if="tab === 'Research' && research">
      <h2>Research (protocol {{ research.protocol }})</h2>
      <table>
        <thead><tr><th>Data / phase</th><th>Revealed</th><th>Hits</th><th>Hit rate</th><th>95 % CI</th><th>Void</th><th>Interrupted</th><th>Status</th><th>p (two-sided)</th></tr></thead>
        <tbody>
          <tr v-for="(g, k) in research.groups" :key="k" :class="{ dim: g.attempts === 0 }">
            <td>{{ k }}</td><td>{{ g.n }}</td><td>{{ g.hits }}</td><td>{{ pct(g.hit_rate) }}</td>
            <td>{{ g.n ? `${pct(g.ci95[0])} – ${pct(g.ci95[1])}` : '—' }}</td><td>{{ g.void }}</td><td>{{ g.interrupted }}</td>
            <td>{{ g.status }}</td><td>{{ g.p_value == null ? '—' : g.p_value.toFixed(3) }}</td>
          </tr>
        </tbody>
      </table>
      <p class="muted">Expected under H0: 50 %. Exploratory and incomplete results carry no inferential claim; 100 trials cannot establish small effects.</p>
      <template v-if="response && (response.n_pre.RED || response.n_pre.BLACK)">
        <h3>Stimulus response (all {{ research.protocol }} trials incl. debug, descriptive)</h3>
        <div class="two">
          <div>
            <p class="muted">After the stimulus (manipulation check, 0 = stimulus onset ± 0.25 s). RED n={{ response.n_post.RED }}, BLACK n={{ response.n_post.BLACK }}. Mean peak 1–6 s: RED {{ response.post_peak_mean.RED?.toFixed(3) ?? '—' }} µS, BLACK {{ response.post_peak_mean.BLACK?.toFixed(3) ?? '—' }} µS.</p>
            <LineChart :lines="[{ name: 'after RED', values: response.post.RED ?? [], color: '#dc2626' }, { name: 'after BLACK', values: response.post.BLACK ?? [], color: '#111827' }]" :step-s="response.step_s" />
          </div>
          <div>
            <p class="muted">Before the stimulus = the prediction window (the hypothesis). RED n={{ response.n_pre.RED }}, BLACK n={{ response.n_pre.BLACK }}. Change relative to the 2 s baseline.</p>
            <LineChart :lines="pairLines(response.pre)" :step-s="response.step_s" :marker="2" />
          </div>
        </div>
        <p class="muted">Expectation control: mean pre-window change by the number of BLACK trials in a row before the trial —
          <span v-for="(v, k) in response.expectation" :key="k">{{ k }}: {{ v.mean_delta_scl_us?.toFixed(3) }} µS (n={{ v.n }}); </span>
        </p>
      </template>
      <template v-if="comparison && comparison.n_trials">
        <h3>Models vs baselines ({{ comparison.provenance }}, {{ comparison.n_trials }} revealed trials)</h3>
        <RateChart :lines="rateLines" />
        <table>
          <thead><tr><th>Predictor</th><th>Type</th><th>Trials</th><th>Hits</th><th>Hit rate</th><th>95 % CI</th></tr></thead>
          <tbody>
            <tr v-for="r in [...comparison.models, ...comparison.baselines]" :key="r.model" :class="{ dim: r.family === 'baseline' }">
              <td>{{ r.model }}</td><td>{{ r.family }} {{ r.status }}</td><td>{{ r.n }}</td><td>{{ r.hits }}</td><td>{{ pct(r.hit_rate) }}</td>
              <td>{{ r.n ? `${pct(r.ci95[0])} – ${pct(r.ci95[1])}` : '—' }}</td>
            </tr>
          </tbody>
        </table>
        <p class="muted">Baselines are computed afterwards on the same outcome sequence and use no physiological data. Overlapping intervals mean no detectable difference.</p>
      </template>
      <template v-if="selected">
        <SignalChart :samples="selected.signal.samples" :baseline-n="selected.signal.baseline_n" :window-n="selected.signal.window_n" unit="µS" :height="180" />
        <p class="muted">Trial {{ selected.id }} · grey = 2 s baseline · motion fraction {{ selected.signal.qc?.metrics?.motion_fraction }} · {{ selected.signal.qc?.reasons?.join(', ') }}</p>
      </template>
      <table>
        <thead><tr><th>Time (UTC)</th><th>#</th><th>Phase</th><th>Data</th><th>Protocol</th><th>State</th><th>Prediction</th><th>Outcome</th><th>Hit</th><th /></tr></thead>
        <tbody>
          <tr v-for="t in research.trials" :key="t.id">
            <td>{{ t.created_utc }}</td><td>{{ t.idx }}</td><td>{{ t.phase }}</td><td>{{ t.provenance }}</td><td>{{ t.protocol_id }}</td>
            <td>{{ t.state }} {{ t.void_reason ?? t.interruption_reason ?? '' }}</td>
            <td>{{ t.prediction ?? '' }}</td><td>{{ t.outcome ?? '' }}</td><td>{{ t.hit == null ? '' : t.hit ? '✓' : '✗' }}</td>
            <td><button v-if="t.state !== 'CREATED' && t.state !== 'CAPTURING'" @click="showSignal(t.id)">signal</button></td>
          </tr>
        </tbody>
      </table>
    </section>

    <!-- AI Studio -->
    <section v-if="tab === 'AI Studio'">
      <h2>AI Studio</h2>
      <div class="panel">
        <h3>Training data ({{ status?.provenance }}, features {{ aiData?.features }})</h3>
        <p>
          <b>{{ aiData?.usable ?? 0 }}</b> revealed trials in closed training sessions
          ({{ aiData?.usable_red ?? 0 }} RED / {{ (aiData?.usable ?? 0) - (aiData?.usable_red ?? 0) }} BLACK)
          <span class="muted"> · {{ aiData?.open_sessions ?? 0 }} more in open sessions (close the session to use them) · minimum {{ aiData?.minimum }}</span>
        </p>
        <button class="primary" :disabled="busy || (aiData?.usable ?? 0) < (aiData?.minimum ?? 10)" @click="trainModel">Train logistic regression</button>
        <p class="muted">L2-regularized logistic regression on 5 features (µS): baseline level, change, slope, number and size of rises. Quality is measured by forward-chaining validation: train on earlier trials, test on later ones. Expected accuracy under H0: 50 %.</p>
      </div>
      <table>
        <thead><tr><th>Model</th><th>Family</th><th>Features</th><th>Status</th><th>Examples</th><th>Training acc.</th><th>Validation acc. (forward-chaining)</th><th>SHA-256</th><th /></tr></thead>
        <tbody>
          <tr v-for="m in models.models" :key="m.id" :class="{ activeRow: m.id === models.active }" @click="shownModel = m">
            <td>{{ m.id }} <b v-if="m.id === models.active">(active)</b></td><td>{{ m.family }}</td><td>{{ m.artifact.features?.version }}</td><td>{{ m.status }}</td>
            <td>{{ m.artifact.training?.n_trials ?? '—' }}</td>
            <td>{{ m.artifact.training?.train_hits != null ? pct(m.artifact.training.train_hits / m.artifact.training.n_trials) : '—' }}</td>
            <td>{{ cvAcc(m) == null ? '—' : `${pct(cvAcc(m))} (${m.artifact.training?.cv_hits}/${m.artifact.training?.cv_tested})` }}</td>
            <td class="mono">{{ m.sha256.slice(0, 12) }}</td>
            <td>
              <button v-if="m.id !== models.active" @click.stop="activate(m.id)">Activate</button>
              <button v-if="m.status !== 'frozen'" @click.stop="freeze(m.id)">Freeze</button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="shownModel?.artifact.training" class="panel">
        <h3>{{ shownModel.id }} — standardized coefficients</h3>
        <table>
          <thead><tr><th>Feature</th><th>Coefficient</th><th /></tr></thead>
          <tbody>
            <tr v-for="(name, i) in shownModel.artifact.features?.names ?? []" :key="name">
              <td>{{ name }}</td><td class="mono">{{ shownModel.artifact.training.standardized_weights?.[i] }}</td>
              <td><span class="bar" :class="{ neg: Number(shownModel.artifact.training.standardized_weights?.[i] ?? 0) < 0 }" :style="{ width: `${Math.min(100, Math.abs(Number(shownModel.artifact.training.standardized_weights?.[i] ?? 0)) * 200)}px` }" /></td>
            </tr>
          </tbody>
        </table>
        <p class="muted">Positive (red bar) pushes towards RED, negative (dark bar) towards BLACK. Trained {{ shownModel.artifact.training.created_utc }} on {{ shownModel.artifact.training.n_trials }} trials.</p>
      </div>
      <h3>Protocol {{ status?.protocol.id }}</h3>
      <p class="muted">SHA-256 {{ status?.protocol.sha256.slice(0, 16) }}… · {{ status?.protocol.locked ? 'locked' : 'provisional — lock before the confirmatory series' }}</p>
      <button v-if="!status?.protocol.locked" :disabled="busy" @click="lockProtocol">Lock protocol</button>
    </section>
  </div>
</template>

<style>
body { margin: 0; font-family: system-ui, sans-serif; color: #1d2329; background: #f6f7f8; }
.app { max-width: 1200px; margin: 0 auto; padding: 0 16px 40px; }
header { display: flex; gap: 12px; align-items: center; padding: 12px 0; border-bottom: 1px solid #d5d9dd; flex-wrap: wrap; }
nav { margin-left: auto; display: flex; gap: 4px; }
nav button { border: 1px solid #cbd5e1; background: #fff; padding: 6px 14px; cursor: pointer; }
nav button.active { background: #0f766e; color: #fff; border-color: #0f766e; }
.chip { font-size: 12px; padding: 2px 8px; border: 1px solid #0f766e; color: #0f766e; }
.chip.simulated { border-color: #b45309; color: #b45309; }
.muted { color: #64748b; font-size: 13px; }
.mono { font-family: ui-monospace, monospace; font-size: 13px; }
.error { color: #b91c1c; }
.row { display: flex; gap: 12px; align-items: center; margin: 12px 0; flex-wrap: wrap; }
.panel, .participant { background: #fff; padding: 16px; border: 1px solid #e2e8f0; margin: 12px 0; }
.participant { text-align: center; }
.panel.debug { border-color: #b45309; background: #fffbeb; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.participant .message { font-size: 26px; margin: 8px 0; }
.participant .progress { color: #64748b; }
button.primary { background: #0f766e; color: #fff; border: 0; padding: 8px 18px; cursor: pointer; }
button.primary:disabled { opacity: 0.5; }
button.big { font-size: 18px; padding: 12px 28px; }
.countdown { font-size: 28px; color: #0f766e; font-weight: 600; }
.result { display: flex; gap: 16px; margin: 12px 0; justify-content: center; }
.card { border: 2px solid #cbd5e1; padding: 14px 24px; min-width: 130px; text-align: center; background: #fff; font-size: 18px; }
.card.red { border-color: #b91c1c; color: #b91c1c; }
.card.black { border-color: #111827; color: #111827; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; background: #fff; font-size: 13px; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 4px 8px; text-align: left; }
tr.dim { color: #94a3b8; }
tr.activeRow { background: #f0fdfa; }
.ok { color: #0f766e; }
.bar { display: inline-block; height: 10px; background: #b91c1c; }
.bar.neg { background: #111827; }
h3 { margin: 4px 0 8px; font-size: 15px; }
.lotto-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; max-width: 520px; margin: 12px 0; }
.lotto-grid .cell { position: relative; height: 44px; border: 1px solid #e2e8f0; background: #f8fafc; overflow: hidden; }
.lotto-grid .cell span { position: absolute; top: 2px; left: 4px; font-size: 12px; z-index: 1; }
.lotto-grid .cell i { position: absolute; bottom: 0; left: 0; right: 0; background: #7c3aed55; }
.lotto-grid .cell.drawn { border: 2px solid #16a34a; }
.lotto-grid.keno { grid-template-columns: repeat(10, 1fr); max-width: 700px; }
td.win { background: #dcfce7; font-weight: 600; }
</style>

export const IL_LAB_ONLY = 'IL_LAB_ONLY'

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-IL-Client': 'lab' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error((data as { detail?: string }).detail ?? `HTTP ${res.status}`)
  return data as T
}

export const api = {
  get: <T>(path: string) => call<T>('GET', path),
  post: <T>(path: string, body: unknown = {}) => call<T>('POST', path, body),
}

export interface Status {
  version: string
  source: string
  provenance: string
  iti_s: [number, number]
  window_s: number
  active_model: Model | null
  protocol: { id: string; sha256: string; locked: boolean }
}
export interface Model {
  id: string
  family: string
  status: string
  sha256: string
  artifact: {
    features?: { version: string; names: string[] }
    training?: {
      n_trials: number
      n_red?: number
      cv_hits: number
      cv_tested: number
      created_utc: string
      train_hits?: number
      standardized_weights?: string[]
    }
  }
}
export interface Session {
  id: string
  phase: string
  provenance: string
  attempts: number
  revealed: number
  closed_seq: number | null
  protocol_id: string | null
  target_revealed: number | null
  max_attempts: number | null
}
export interface Segment {
  t_offset_s: number
  samples: number[]
  qc?: { verdict: string; reasons: string[]; warnings: string[] }
}

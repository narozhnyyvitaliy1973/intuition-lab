/** The four product sections shared by both builds. */
export const SECTIONS = ['Laboratory', 'Experiment', 'AI Studio', 'Research'] as const
export type Section = (typeof SECTIONS)[number]

export type Role = 'lab' | 'showcase'

/** What each role may do (requirement 1.2). The UI renders only advertised capabilities. */
export interface Capabilities {
  role: Role
  deviceControl: boolean
  runExperiments: boolean
  train: boolean
  export: boolean
  download: boolean
}

export function defaultCapabilities(role: Role): Capabilities {
  return role === 'lab'
    ? { role, deviceControl: true, runExperiments: true, train: true, export: true, download: false }
    : { role, deviceControl: false, runExperiments: false, train: false, export: false, download: true }
}

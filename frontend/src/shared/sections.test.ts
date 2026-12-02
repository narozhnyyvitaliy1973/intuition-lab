import { describe, expect, it } from 'vitest'
import { defaultCapabilities, SECTIONS } from './sections'

describe('sections and capabilities', () => {
  it('has the four product sections', () => {
    expect(SECTIONS).toEqual(['Laboratory', 'Experiment', 'AI Studio', 'Research'])
  })

  it('showcase can never control devices, run experiments, train or export', () => {
    const caps = defaultCapabilities('showcase')
    expect([caps.deviceControl, caps.runExperiments, caps.train, caps.export]).toEqual([
      false,
      false,
      false,
      false,
    ])
    expect(caps.download).toBe(true)
  })

  it('lab has experiment capabilities', () => {
    expect(defaultCapabilities('lab').runExperiments).toBe(true)
  })
})

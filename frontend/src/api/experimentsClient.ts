export interface Experiment {
  experiment_id: string
  name: string
  description: string | null
  hypothesis: string | null
  control_variant: string | null
  treatment_variant: string | null
  variants: Record<string, unknown> | null
  traffic_allocation: Record<string, number> | null
  primary_metric: string | null
  secondary_metrics: string[] | null
  guardrail_metrics: string[] | null
  status: string
}

export interface ExperimentStatistics {
  control_rate: number
  control_ci_95: [number, number]
  treatment_rate: number
  treatment_ci_95: [number, number]
  absolute_lift: number
  relative_lift_pct: number | null
  diff_ci_95: [number, number]
  z_stat: number
  p_value: number
  alpha: number
  significant: boolean
}

export interface ExperimentResults {
  experiment_id: string
  name: string
  hypothesis: string
  status: string
  primary_metric: string
  control_variant: string
  treatment_variant: string
  control_n: number
  control_conversions: number
  treatment_n: number
  treatment_conversions: number
  guardrails: Record<string, { searches: number; zero_result_rate_pct: number | null }>
  is_synthetic_demo_data: boolean
  data_note: string
  statistics: ExperimentStatistics | null
  decision: 'ship' | 'do_not_ship' | 'inconclusive'
  decision_reasoning: string
}

import { API_BASE } from './base'

export async function listExperiments(): Promise<Experiment[]> {
  const res = await fetch(`${API_BASE}/experiments`)
  if (!res.ok) throw new Error('Failed to load experiments.')
  return res.json()
}

export async function getExperimentResults(experimentId: string): Promise<ExperimentResults> {
  const res = await fetch(`${API_BASE}/experiments/${encodeURIComponent(experimentId)}/results`)
  if (!res.ok) throw new Error('Failed to load experiment results.')
  return res.json()
}

export async function updateExperimentStatus(experimentId: string, status: string): Promise<Experiment> {
  const res = await fetch(`${API_BASE}/experiments/${encodeURIComponent(experimentId)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail || 'Failed to update experiment status.')
  }
  return res.json()
}

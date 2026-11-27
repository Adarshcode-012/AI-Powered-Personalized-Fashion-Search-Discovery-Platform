import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { listExperiments, getExperimentResults, updateExperimentStatus } from '../api/experimentsClient'

function fmtPct(v: number | null | undefined): string {
  return v === null || v === undefined ? '—' : `${(v * 100).toFixed(2)}%`
}
function fmtCi(ci: [number, number] | null | undefined): string {
  if (!ci) return '—'
  return `[${(ci[0] * 100).toFixed(2)}%, ${(ci[1] * 100).toFixed(2)}%]`
}

const DECISION_STYLES: Record<string, string> = {
  ship: 'bg-green-50 text-green-700 border-green-200',
  do_not_ship: 'bg-red-50 text-red-700 border-red-200',
  inconclusive: 'bg-amber-50 text-amber-700 border-amber-200',
}

export function ExperimentsPage() {
  const [selected, setSelected] = useState<string | null>(null)
  const queryClient = useQueryClient()

  const { data: experiments, isLoading, isError } = useQuery({
    queryKey: ['experiments'],
    queryFn: listExperiments,
  })

  const { data: results, isLoading: resultsLoading, isError: resultsError } = useQuery({
    queryKey: ['experiment-results', selected],
    queryFn: () => getExperimentResults(selected as string),
    enabled: !!selected,
  })

  const [transitionError, setTransitionError] = useState<string | null>(null)

  async function handleTransition(experimentId: string, status: string) {
    setTransitionError(null)
    try {
      await updateExperimentStatus(experimentId, status)
      queryClient.invalidateQueries({ queryKey: ['experiments'] })
    } catch (e) {
      setTransitionError(e instanceof Error ? e.message : 'Failed to update status.')
    }
  }

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-semibold text-neutral-900 mb-1">Experiments</h1>
      <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2 mb-6 inline-block">
        Demo dashboard. Exposures come from API requests and outcomes use synthetic data.
      </p>

      {isError && <p className="text-red-600 mb-4">Could not load experiments.</p>}
      {isLoading && <p className="text-neutral-500 mb-4">Loading…</p>}

      <div className="grid md:grid-cols-2 gap-6">
        <div>
          <h2 className="text-lg font-medium text-neutral-900 mb-3">All Experiments</h2>
          <div className="space-y-2">
            {experiments?.map((exp) => (
              <button
                key={exp.experiment_id}
                onClick={() => setSelected(exp.experiment_id)}
                className={`w-full text-left border rounded-lg p-3 hover:bg-neutral-50 ${
                  selected === exp.experiment_id ? 'border-neutral-900' : 'border-neutral-200'
                }`}
              >
                <div className="flex justify-between items-center">
                  <span className="font-medium text-sm text-neutral-900">{exp.name}</span>
                  <span className="text-xs px-2 py-0.5 rounded bg-neutral-100 text-neutral-600">
                    {exp.status}
                  </span>
                </div>
                <div className="text-xs text-neutral-500 mt-1">{exp.primary_metric}</div>
              </button>
            ))}
            {experiments && experiments.length === 0 && (
              <p className="text-sm text-neutral-400">
                No experiments yet. Create one using POST /experiments.
              </p>
            )}
          </div>
        </div>

        <div>
          <h2 className="text-lg font-medium text-neutral-900 mb-3">Details</h2>
          {!selected && <p className="text-sm text-neutral-400">Select an experiment.</p>}
          {selected && experiments && (() => {
            const exp = experiments.find((e) => e.experiment_id === selected)
            if (!exp) return null
            return (
              <div className="border border-neutral-200 rounded-lg p-4 mb-4">
                <p className="text-sm text-neutral-700 mb-3">{exp.hypothesis}</p>
                <div className="flex gap-2 flex-wrap">
                  {['draft', 'running', 'paused', 'completed'].map((s) => (
                    <button
                      key={s}
                      onClick={() => handleTransition(exp.experiment_id, s)}
                      disabled={s === exp.status}
                      className={`text-xs px-3 py-1 rounded border ${
                        s === exp.status
                          ? 'bg-neutral-900 text-white border-neutral-900'
                          : 'border-neutral-300 hover:bg-neutral-50'
                      }`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
                {transitionError && <p className="text-xs text-red-600 mt-2">{transitionError}</p>}
              </div>
            )
          })()}

          {resultsLoading && <p className="text-neutral-500 text-sm">Loading results…</p>}
          {resultsError && <p className="text-red-600 text-sm">Could not load results.</p>}
          {results && (
            <div className="border border-neutral-200 rounded-lg p-4">
              <div
                className={`text-sm font-medium px-3 py-2 rounded border mb-4 ${
                  DECISION_STYLES[results.decision] ?? ''
                }`}
              >
                {results.decision.toUpperCase().replace('_', ' ')} — {results.decision_reasoning}
              </div>

              <table className="w-full text-sm mb-4">
                <thead>
                  <tr className="text-neutral-500 text-left">
                    <th className="py-1"></th>
                    <th className="py-1">{results.control_variant}</th>
                    <th className="py-1">{results.treatment_variant}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="py-1 text-neutral-500">Sessions (n)</td>
                    <td>{results.control_n}</td>
                    <td>{results.treatment_n}</td>
                  </tr>
                  <tr>
                    <td className="py-1 text-neutral-500">Conversions</td>
                    <td>{results.control_conversions}</td>
                    <td>{results.treatment_conversions}</td>
                  </tr>
                  {results.statistics && (
                    <>
                      <tr>
                        <td className="py-1 text-neutral-500">Rate</td>
                        <td>{fmtPct(results.statistics.control_rate)}</td>
                        <td>{fmtPct(results.statistics.treatment_rate)}</td>
                      </tr>
                      <tr>
                        <td className="py-1 text-neutral-500">95% CI</td>
                        <td>{fmtCi(results.statistics.control_ci_95)}</td>
                        <td>{fmtCi(results.statistics.treatment_ci_95)}</td>
                      </tr>
                    </>
                  )}
                </tbody>
              </table>

              {results.statistics && (
                <div className="text-sm space-y-1 mb-4">
                  <div>Absolute lift: <span className="font-medium">{fmtPct(results.statistics.absolute_lift)}</span></div>
                  <div>Relative lift: <span className="font-medium">
                    {results.statistics.relative_lift_pct != null ? `${results.statistics.relative_lift_pct}%` : '—'}
                  </span></div>
                  <div>p-value: <span className="font-medium">{results.statistics.p_value}</span> (α = {results.statistics.alpha})</div>
                  <div>Significant: <span className="font-medium">{results.statistics.significant ? 'Yes' : 'No'}</span></div>
                </div>
              )}

              {Object.keys(results.guardrails).length > 0 && (
                <div className="text-sm">
                  <div className="text-neutral-500 mb-1">Guardrails (zero-result rate)</div>
                  {Object.entries(results.guardrails).map(([variant, g]) => (
                    <div key={variant} className="flex justify-between">
                      <span>{variant}</span>
                      <span>{g.zero_result_rate_pct ?? '—'}%</span>
                    </div>
                  ))}
                </div>
              )}

              <p className="text-xs text-neutral-400 mt-4">{results.data_note}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

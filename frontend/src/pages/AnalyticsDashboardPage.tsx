import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  getSearchAnalytics, getQueryAnalytics, getZeroResultAnalytics, getRootCauseReport,
} from '../api/analyticsClient'

function fmtPct(v: number | null | undefined): string {
  return v === null || v === undefined ? '—' : `${v}%`
}
function fmtNum(v: number | null | undefined): string {
  return v === null || v === undefined ? '—' : v.toLocaleString()
}

function KpiCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="border border-neutral-200 rounded-lg p-4">
      <div className="text-xs text-neutral-500 uppercase tracking-wide">{label}</div>
      <div className="text-2xl font-semibold text-neutral-900 mt-1">{value}</div>
      {sub && <div className="text-xs text-neutral-400 mt-1">{sub}</div>}
    </div>
  )
}

function FunnelBar({ label, count, pct }: { label: string; count: number; pct: number | null }) {
  const width = pct ?? 0
  return (
    <div className="mb-3">
      <div className="flex justify-between text-sm text-neutral-600 mb-1">
        <span>{label}</span>
        <span>{fmtNum(count)} ({fmtPct(pct)})</span>
      </div>
      <div className="h-2 bg-neutral-100 rounded">
        <div className="h-2 bg-neutral-800 rounded" style={{ width: `${Math.min(width, 100)}%` }} />
      </div>
    </div>
  )
}

export function AnalyticsDashboardPage() {
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [searchMode, setSearchMode] = useState('')
  const [rootCauseQuery, setRootCauseQuery] = useState('')
  const [rootCauseSubmitted, setRootCauseSubmitted] = useState('')

  const filters = {
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
    search_mode: searchMode || undefined,
  }

  const { data: search, isLoading: searchLoading, isError: searchError } = useQuery({
    queryKey: ['analytics-search', filters],
    queryFn: () => getSearchAnalytics(filters),
  })
  const { data: queries, isLoading: queriesLoading } = useQuery({
    queryKey: ['analytics-queries', filters],
    queryFn: () => getQueryAnalytics(filters, 15),
  })
  const { data: zeroResults } = useQuery({
    queryKey: ['analytics-zero-results', filters],
    queryFn: () => getZeroResultAnalytics(filters),
  })
  const { data: rootCause, isLoading: rootCauseLoading, isError: rootCauseError } = useQuery({
    queryKey: ['root-cause', rootCauseSubmitted],
    queryFn: () => getRootCauseReport(rootCauseSubmitted),
    enabled: rootCauseSubmitted.length > 0,
  })

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-semibold text-neutral-900 mb-1">Search Analytics</h1>
      <p className="text-sm text-neutral-500 mb-2">
        Computed from this environment's seeded data — a mix of synthetic behavioural
        events and any live traffic against this API. Not real customer behaviour.
      </p>
      <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2 mb-6 inline-block">
        Demo dashboard — data is synthetic (see docs/data-sources.md)
      </p>

      <div className="flex flex-wrap gap-3 items-end mb-6 border border-neutral-200 rounded-lg p-4">
        <label className="text-sm">
          <div className="text-neutral-500 mb-1">From</div>
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)}
                 className="border border-neutral-300 rounded px-2 py-1" />
        </label>
        <label className="text-sm">
          <div className="text-neutral-500 mb-1">To</div>
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)}
                 className="border border-neutral-300 rounded px-2 py-1" />
        </label>
        <label className="text-sm">
          <div className="text-neutral-500 mb-1">Search mode</div>
          <select value={searchMode} onChange={(e) => setSearchMode(e.target.value)}
                  className="border border-neutral-300 rounded px-2 py-1">
            <option value="">All</option>
            <option value="baseline">Baseline</option>
            <option value="ai">AI</option>
            <option value="hybrid">Hybrid</option>
          </select>
        </label>
        {(dateFrom || dateTo || searchMode) && (
          <button
            onClick={() => { setDateFrom(''); setDateTo(''); setSearchMode('') }}
            className="text-sm text-neutral-500 underline"
          >
            Clear filters
          </button>
        )}
      </div>

      {searchError && <p className="text-red-600 mb-4">Could not load analytics.</p>}
      {searchLoading && <p className="text-neutral-500 mb-4">Loading…</p>}

      {search && (
        <>
          <h2 className="text-lg font-medium text-neutral-900 mb-3">Executive Summary</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-8">
            <KpiCard label="Search-to-Purchase Conversion"
                     value={fmtPct(search.kpis.search_to_purchase_conversion_pct)}
                     sub={`${fmtNum(search.kpis.search_sessions_with_purchase)} / ${fmtNum(search.kpis.search_sessions)} sessions`} />
            <KpiCard label="Search CTR" value={fmtPct(search.kpis.search_ctr_pct)}
                     sub={`${fmtNum(search.kpis.clicks)} clicks / ${fmtNum(search.kpis.impressions)} impressions`} />
            <KpiCard label="Add-to-cart rate" value={fmtPct(search.kpis.atc_rate_pct_of_impressions)} />
            <KpiCard label="Zero-result rate" value={fmtPct(search.kpis.zero_result_rate_pct)} />
            <KpiCard label="Abandonment rate" value={fmtPct(search.kpis.abandonment_rate_pct)} />
            <KpiCard label="Reformulation rate" value={fmtPct(search.kpis.reformulation_rate_pct)} />
            <KpiCard label="Avg. clicked position" value={fmtNum(search.kpis.avg_clicked_position)} />
            <KpiCard label="Revenue / search session"
                     value={search.kpis.revenue_per_search_session != null
                       ? `₹${search.kpis.revenue_per_search_session.toLocaleString()}` : '—'} />
          </div>

          <h2 className="text-lg font-medium text-neutral-900 mb-3">Search Funnel</h2>
          <div className="border border-neutral-200 rounded-lg p-4 mb-8 max-w-xl">
            <FunnelBar label="Search" count={search.funnel.search_sessions} pct={100} />
            <FunnelBar label="Impression" count={search.funnel.to_impression} pct={search.funnel.pct_to_impression} />
            <FunnelBar label="Click" count={search.funnel.to_click} pct={search.funnel.pct_to_click} />
            <FunnelBar label="Wishlist / Cart" count={search.funnel.to_wishlist_or_cart} pct={search.funnel.pct_to_wishlist_or_cart} />
            <FunnelBar label="Purchase" count={search.funnel.to_purchase} pct={search.funnel.pct_to_purchase} />
          </div>
        </>
      )}

      <h2 className="text-lg font-medium text-neutral-900 mb-3">Query Performance</h2>
      {queriesLoading && <p className="text-neutral-500 mb-4">Loading…</p>}
      {queries && (
        <div className="overflow-x-auto mb-8">
          <table className="w-full text-sm border border-neutral-200 rounded-lg overflow-hidden">
            <thead className="bg-neutral-50 text-neutral-500 text-left">
              <tr>
                <th className="px-3 py-2">Query</th>
                <th className="px-3 py-2">Searches</th>
                <th className="px-3 py-2">Sessions</th>
                <th className="px-3 py-2">Avg results</th>
                <th className="px-3 py-2">Clicks</th>
                <th className="px-3 py-2">Conversion</th>
              </tr>
            </thead>
            <tbody>
              {queries.rows.map((r) => (
                <tr key={r.query} className="border-t border-neutral-100 hover:bg-neutral-50">
                  <td className="px-3 py-2">
                    <button className="text-left underline decoration-dotted"
                            onClick={() => { setRootCauseQuery(r.query); setRootCauseSubmitted(r.query) }}>
                      {r.query}
                    </button>
                  </td>
                  <td className="px-3 py-2">{fmtNum(r.search_count)}</td>
                  <td className="px-3 py-2">{fmtNum(r.unique_sessions)}</td>
                  <td className="px-3 py-2">{fmtNum(r.avg_result_count)}</td>
                  <td className="px-3 py-2">{fmtNum(r.clicks)}</td>
                  <td className="px-3 py-2">{fmtPct(r.conversion_rate_pct)}</td>
                </tr>
              ))}
              {queries.rows.length === 0 && (
                <tr><td colSpan={6} className="px-3 py-4 text-neutral-400">No queries in this range.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      <h2 className="text-lg font-medium text-neutral-900 mb-3">Zero-Result Queries</h2>
      <div className="border border-neutral-200 rounded-lg p-4 mb-8">
        {zeroResults && zeroResults.rows.length > 0 ? (
          <ul className="text-sm space-y-1">
            {zeroResults.rows.map((r) => (
              <li key={r.query} className="flex justify-between">
                <span>{r.query}</span>
                <span className="text-neutral-500">{r.zero_result_count} searches</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-neutral-400">
            None in this range — see docs/analytics.md (the synthetic dataset alone
            doesn't include zero-result searches; try a real query like
            "xyznonexistent" through search first).
          </p>
        )}
      </div>

      <h2 className="text-lg font-medium text-neutral-900 mb-3">Root-Cause Explorer</h2>
      <div className="border border-neutral-200 rounded-lg p-4 mb-8">
        <form
          className="flex gap-2 mb-4"
          onSubmit={(e) => { e.preventDefault(); setRootCauseSubmitted(rootCauseQuery.trim()) }}
        >
          <input
            type="text" value={rootCauseQuery} onChange={(e) => setRootCauseQuery(e.target.value)}
            placeholder="Exact query text, e.g. 'party dress under 2000'"
            className="border border-neutral-300 rounded px-3 py-1.5 flex-1 text-sm"
          />
          <button type="submit" className="bg-neutral-900 text-white text-sm px-4 py-1.5 rounded">
            Investigate
          </button>
        </form>

        {rootCauseLoading && <p className="text-neutral-500 text-sm">Loading…</p>}
        {rootCauseError && <p className="text-red-600 text-sm">Could not load report.</p>}
        {rootCause && (
          <div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
              <KpiCard label="Searches" value={fmtNum(rootCause.search_count)} />
              <KpiCard label="Sessions clicked" value={`${fmtNum(rootCause.sessions_clicked)} / ${fmtNum(rootCause.sessions)}`} />
              <KpiCard label="Sessions purchased" value={fmtNum(rootCause.sessions_purchased)} />
              <KpiCard label="Zero-result searches" value={fmtNum(rootCause.zero_result_count)} />
            </div>
            <div className="text-sm">
              <div className="text-neutral-500 mb-1">Observations (evidence, not conclusions):</div>
              <ul className="list-disc pl-5 space-y-1">
                {rootCause.observations.map((o, i) => <li key={i}>{o}</li>)}
              </ul>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

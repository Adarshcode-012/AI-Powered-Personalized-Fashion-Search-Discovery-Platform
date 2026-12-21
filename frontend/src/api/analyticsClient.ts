export interface KPISummary {
  search_sessions: number
  search_sessions_with_purchase: number
  search_to_purchase_conversion_pct: number | null
  impressions: number
  clicks: number
  search_ctr_pct: number | null
  add_to_cart_events: number
  atc_rate_pct_of_impressions: number | null
  abandoned_sessions: number
  abandonment_rate_pct: number | null
  zero_result_searches: number
  zero_result_rate_pct: number | null
  search_to_cart_pct: number | null
  reformulations: number
  reformulation_rate_pct: number | null
  avg_clicked_position: number | null
  filter_usage_rate_pct: number | null
  attributed_revenue: number | null
  revenue_per_search_session: number | null
}

export interface SearchFunnel {
  search_sessions: number
  to_impression: number
  pct_to_impression: number | null
  to_click: number
  pct_to_click: number | null
  to_wishlist_or_cart: number
  pct_to_wishlist_or_cart: number | null
  to_purchase: number
  pct_to_purchase: number | null
}

export interface QueryPerformanceRow {
  query: string
  search_count: number
  unique_sessions: number
  avg_result_count: number | null
  zero_result_rate_pct: number | null
  clicks: number
  purchase_events: number
  converting_sessions: number
  conversion_rate_pct: number | null
}

export interface ZeroResultRow {
  query: string
  zero_result_count: number
  unique_users: number
}

export interface RootCauseReport {
  query: string
  search_count: number
  sessions: number
  avg_result_count: number | null
  zero_result_count: number
  sessions_clicked: number
  sessions_added_to_cart: number
  sessions_purchased: number
  matching_catalog_products: number
  matching_catalog_available: number
  shown_products: Array<{
    product_id: string
    title: string
    category: string
    price: number
    rating: number | null
    availability: boolean
    impressions: number
    clicks: number
    ctr_pct: number | null
    purchases: number
  }>
  observations: string[]
}

import { API_BASE } from './base'

export interface AnalyticsFilters {
  date_from?: string
  date_to?: string
  search_mode?: string
}

function qs(filters: AnalyticsFilters = {}): string {
  const params = new URLSearchParams()
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  if (filters.search_mode) params.set('search_mode', filters.search_mode)
  const s = params.toString()
  return s ? `?${s}` : ''
}

export async function getSearchAnalytics(
  filters: AnalyticsFilters = {},
): Promise<{ kpis: KPISummary; funnel: SearchFunnel }> {
  const res = await fetch(`${API_BASE}/analytics/search${qs(filters)}`)
  if (!res.ok) throw new Error('Failed to load analytics.')
  return res.json()
}

export async function getQueryAnalytics(
  filters: AnalyticsFilters = {}, limit = 20,
): Promise<{ rows: QueryPerformanceRow[] }> {
  const params = qs(filters)
  const sep = params ? '&' : '?'
  const res = await fetch(`${API_BASE}/analytics/queries${params}${sep}limit=${limit}`)
  if (!res.ok) throw new Error('Failed to load query analytics.')
  return res.json()
}

export async function getZeroResultAnalytics(
  filters: AnalyticsFilters = {},
): Promise<{ rows: ZeroResultRow[] }> {
  const res = await fetch(`${API_BASE}/analytics/zero-results${qs(filters)}`)
  if (!res.ok) throw new Error('Failed to load zero-result analytics.')
  return res.json()
}

export async function getRootCauseReport(query: string): Promise<RootCauseReport> {
  const res = await fetch(`${API_BASE}/analytics/root-cause?query=${encodeURIComponent(query)}`)
  if (!res.ok) throw new Error('Failed to load root-cause report.')
  return res.json()
}

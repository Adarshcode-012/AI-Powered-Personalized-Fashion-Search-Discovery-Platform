import type { ProductDetail, SearchRequest, SearchResponse } from '../types/search'

// Both Vite and nginx proxy /api to the backend.
import { API_BASE } from './base'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export async function searchProducts(request: SearchRequest): Promise<SearchResponse> {
  const res = await fetch(`${API_BASE}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new ApiError(
      typeof body.detail === 'string' ? body.detail : 'Search failed. Please try again.',
      res.status,
    )
  }
  return res.json()
}

export async function getSuggestions(
  q: string, userId?: string | null, sessionId?: string | null,
): Promise<{ suggestions: string[]; source: string }> {
  const params = new URLSearchParams({ q })
  if (userId) params.set('user_id', userId)
  if (sessionId) params.set('session_id', sessionId)
  const res = await fetch(`${API_BASE}/suggestions?${params.toString()}`)
  if (!res.ok) {
    return { suggestions: [], source: 'error' }
  }
  return res.json()
}

export async function getProduct(productId: string): Promise<ProductDetail> {
  const res = await fetch(`${API_BASE}/products/${encodeURIComponent(productId)}`)
  if (res.status === 404) {
    throw new ApiError('Product not found.', 404)
  }
  if (!res.ok) {
    throw new ApiError('Could not load this product. Please try again.', res.status)
  }
  return res.json()
}

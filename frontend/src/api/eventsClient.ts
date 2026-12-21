import { API_BASE } from './base'

export class EventApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export interface WishlistItem {
  product_id: string
  title: string
  brand: string
  subcategory?: string | null
  color?: string | null
  price: number
  image_url: string | null
  added_at: string
}

export interface UserProfile {
  user_id: string
  exists: boolean
  declared_category: string | null
  declared_brand: string | null
  declared_colors: string[]
  declared_fit: string | null
  declared_average_price: number | null
  category_affinity: Record<string, number>
  brand_affinity: Record<string, number>
  color_affinity: Record<string, number>
  fit_affinity: Record<string, number>
  observed_price_point: number | null
  interaction_count: number
  has_sufficient_history: boolean
}

export async function recordEvent(payload: {
  event_type: string
  session_id: string
  user_id?: string | null
  product_id?: string | null
  query?: string | null
  metadata?: Record<string, unknown> | null
}): Promise<void> {
  const res = await fetch(`${API_BASE}/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    // Let callers decide how to handle event logging failures.
    throw new EventApiError(body.detail || 'Failed to record event.', res.status)
  }
}

export async function getWishlist(userId: string): Promise<{ user_id: string; items: WishlistItem[] }> {
  const res = await fetch(`${API_BASE}/users/${encodeURIComponent(userId)}/wishlist`)
  if (!res.ok) throw new EventApiError('Failed to load wishlist.', res.status)
  return res.json()
}

export async function getUserProfile(userId: string): Promise<UserProfile> {
  const res = await fetch(`${API_BASE}/users/${encodeURIComponent(userId)}/profile`)
  if (!res.ok) throw new EventApiError('Failed to load profile.', res.status)
  return res.json()
}

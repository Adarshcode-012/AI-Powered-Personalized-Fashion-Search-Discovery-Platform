import { useRef } from 'react'

const STORAGE_KEY = 'stylesearch_session_id'

function getOrCreateSessionId(): string {
  try {
    const existing = window.sessionStorage.getItem(STORAGE_KEY)
    if (existing) return existing
    const id = crypto.randomUUID()
    window.sessionStorage.setItem(STORAGE_KEY, id)
    return id
  } catch {
    // Use an in-memory session ID if storage is unavailable.
    return crypto.randomUUID()
  }
}

export function useSessionId(): string {
  const ref = useRef<string | null>(null)
  if (ref.current === null) {
    ref.current = getOrCreateSessionId()
  }
  return ref.current
}

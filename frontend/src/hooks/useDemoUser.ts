import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'stylesearch_demo_user'

export function useDemoUser(): [string, (userId: string) => void] {
  const [userId, setUserIdState] = useState<string>(() => {
    try {
      return window.localStorage.getItem(STORAGE_KEY) ?? ''
    } catch {
      return ''
    }
  })

  const setUserId = useCallback((next: string) => {
    setUserIdState(next)
    try {
      if (next) window.localStorage.setItem(STORAGE_KEY, next)
      else window.localStorage.removeItem(STORAGE_KEY)
    } catch {
      // Keep persona state in memory if localStorage is unavailable.
    }
  }, [])

  useEffect(() => {
    function onStorage(e: StorageEvent) {
      if (e.key === STORAGE_KEY) setUserIdState(e.newValue ?? '')
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  return [userId, setUserId]
}

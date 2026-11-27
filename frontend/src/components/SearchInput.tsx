import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getSuggestions } from '../api/client'
import { useDebouncedValue } from '../hooks/useDebouncedValue'

interface SearchInputProps {
  initialValue: string
  userId?: string | null
  sessionId: string
  onSubmit: (value: string) => void
}

export function SearchInput({ initialValue, userId, sessionId, onSubmit }: SearchInputProps) {
  const [value, setValue] = useState(initialValue)
  const [isOpen, setIsOpen] = useState(false)
  const [highlightedIndex, setHighlightedIndex] = useState(-1)
  const containerRef = useRef<HTMLDivElement>(null)
  const debouncedValue = useDebouncedValue(value, 200)

  useEffect(() => setValue(initialValue), [initialValue])

  const { data } = useQuery({
    queryKey: ['suggestions', debouncedValue, userId, sessionId],
    queryFn: () => getSuggestions(debouncedValue, userId, sessionId),
    enabled: debouncedValue.trim().length >= 2 && isOpen,
    staleTime: 30_000,
  })

  const suggestions = data?.suggestions ?? []

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  function submit(text: string) {
    setIsOpen(false)
    setHighlightedIndex(-1)
    onSubmit(text)
  }

  return (
    <div ref={containerRef} className="relative flex-1">
      <label htmlFor="search-input" className="sr-only">
        Search for fashion products
      </label>
      <input
        id="search-input"
        type="search"
        role="combobox"
        aria-expanded={isOpen && suggestions.length > 0}
        aria-controls="search-suggestions"
        aria-autocomplete="list"
        value={value}
        placeholder='Try "black oversized shirt under 1500"'
        className="w-full border border-neutral-300 rounded px-3 py-2 text-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-neutral-900"
        onChange={(e) => {
          setValue(e.target.value)
          setIsOpen(true)
          setHighlightedIndex(-1)
        }}
        onFocus={() => setIsOpen(true)}
        onKeyDown={(e) => {
          if (!isOpen || suggestions.length === 0) {
            if (e.key === 'Enter') submit(value)
            return
          }
          if (e.key === 'ArrowDown') {
            e.preventDefault()
            setHighlightedIndex((i) => Math.min(i + 1, suggestions.length - 1))
          } else if (e.key === 'ArrowUp') {
            e.preventDefault()
            setHighlightedIndex((i) => Math.max(i - 1, -1))
          } else if (e.key === 'Enter') {
            e.preventDefault()
            submit(highlightedIndex >= 0 ? suggestions[highlightedIndex] : value)
          } else if (e.key === 'Escape') {
            setIsOpen(false)
          }
        }}
      />
      {isOpen && suggestions.length > 0 && (
        <ul
          id="search-suggestions"
          role="listbox"
          className="absolute z-10 mt-1 w-full bg-white border border-neutral-200 rounded shadow-md max-h-64 overflow-auto"
        >
          {suggestions.map((s, i) => (
            <li key={s} role="option" aria-selected={i === highlightedIndex}>
              <button
                type="button"
                className={`w-full text-left px-3 py-2 text-sm ${
                  i === highlightedIndex ? 'bg-neutral-100' : 'hover:bg-neutral-50'
                }`}
                onMouseDown={(e) => {
                  e.preventDefault()
                  setValue(s)
                  submit(s)
                }}
              >
                {s}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

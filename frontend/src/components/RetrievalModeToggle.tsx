import type { RetrievalMode } from '../types/search'

const OPTIONS: { value: RetrievalMode; label: string; title: string }[] = [
  { value: 'baseline', label: 'Keyword', title: 'Lexical keyword search (Phase 3 baseline)' },
  { value: 'ai', label: 'AI', title: 'Semantic search only' },
  { value: 'hybrid', label: 'Hybrid', title: 'Keyword + semantic combined (recommended)' },
]

export function RetrievalModeToggle({
  value,
  onChange,
}: {
  value: RetrievalMode
  onChange: (v: RetrievalMode) => void
}) {
  return (
    <div className="inline-flex rounded border border-neutral-300 overflow-hidden" role="radiogroup" aria-label="Search mode">
      {OPTIONS.map((opt) => (
        <button
          key={opt.value}
          type="button"
          role="radio"
          aria-checked={value === opt.value}
          title={opt.title}
          onClick={() => onChange(opt.value)}
          className={`px-3 py-1.5 text-xs font-medium transition-colors ${
            value === opt.value
              ? 'bg-neutral-900 text-white'
              : 'bg-white text-neutral-600 hover:bg-neutral-50'
          } ${opt.value !== 'baseline' ? 'border-l border-neutral-300' : ''}`}
        >
          {opt.label}
        </button>
      ))}
    </div>
  )
}

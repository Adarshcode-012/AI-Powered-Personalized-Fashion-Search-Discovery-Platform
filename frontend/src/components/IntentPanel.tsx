import type { QueryIntent } from '../types/search'

export function IntentPanel({ intent }: { intent: QueryIntent }) {
  const entries = Object.entries(intent).filter(([, v]) => v !== null && v !== undefined)
  if (entries.length === 0) return null

  return (
    <div className="mb-3 text-xs text-neutral-500 flex flex-wrap items-center gap-x-1.5 gap-y-1">
      <span className="font-medium text-neutral-600">Understood as:</span>
      {entries.map(([key, value], i) => (
        <span key={key}>
          {String(value)}
          {i < entries.length - 1 && <span className="text-neutral-300"> · </span>}
        </span>
      ))}
    </div>
  )
}

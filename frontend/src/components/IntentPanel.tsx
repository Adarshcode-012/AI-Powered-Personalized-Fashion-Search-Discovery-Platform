import type { QueryIntent } from '../types/search'

const formatPrice = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })

function formatIntentValue(key: string, value: string | number) {
  if (key === 'price_min' && typeof value === 'number') return `Minimum ${formatPrice.format(value)}`
  if (key === 'price_max' && typeof value === 'number') return `Up to ${formatPrice.format(value)}`
  if (key === 'discount' && typeof value === 'number') return `${value}% off`
  return String(value)
}

export function IntentPanel({ intent }: { intent: QueryIntent }) {
  const entries = Object.entries(intent).filter(
    (entry): entry is [string, string | number] => entry[1] != null,
  )
  if (entries.length === 0) return null

  return (
    <div className="mb-3 text-xs text-neutral-500 flex flex-wrap items-center gap-x-1.5 gap-y-1">
      <span className="font-medium text-neutral-600">Understood as:</span>
      {entries.map(([key, value], i) => (
        <span key={key}>
          {formatIntentValue(key, value)}
          {i < entries.length - 1 && <span className="text-neutral-300"> · </span>}
        </span>
      ))}
    </div>
  )
}

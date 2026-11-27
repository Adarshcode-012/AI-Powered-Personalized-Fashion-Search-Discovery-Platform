const DEMO_PERSONAS = [
  { value: '', label: 'Anonymous' },
  { value: 'U001', label: 'U001 — Streetwear' },
  { value: 'U002', label: 'U002 — Sportswear' },
  { value: 'U003', label: 'U003 — Formalwear' },
  { value: 'U004', label: 'U004 — Dresses' },
  { value: 'U005', label: 'U005 — New user (cold start)' },
]

export function DemoPersonaSelector({
  value,
  onChange,
}: {
  value: string
  onChange: (userId: string) => void
}) {
  return (
    <div className="flex items-center gap-2">
      <label htmlFor="demo-persona" className="text-xs text-neutral-500">
        View as
      </label>
      <select
        id="demo-persona"
        className="border border-neutral-300 rounded px-2 py-1.5 text-xs"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {DEMO_PERSONAS.map((p) => (
          <option key={p.value} value={p.value}>
            {p.label}
          </option>
        ))}
      </select>
    </div>
  )
}

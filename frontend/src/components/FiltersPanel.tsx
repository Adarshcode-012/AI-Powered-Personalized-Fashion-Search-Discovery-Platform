import type { SearchFilters } from '../types/search'

const CATEGORIES = [
  't-shirts', 'shirts', 'jeans', 'trousers', 'dresses', 'skirts',
  'jackets', 'hoodies', 'sneakers', 'shoes', 'sandals', 'accessories',
]

interface FiltersPanelProps {
  filters: SearchFilters
  onChange: (filters: SearchFilters) => void
}

export function FiltersPanel({ filters, onChange }: FiltersPanelProps) {
  function update(patch: Partial<SearchFilters>) {
    onChange({ ...filters, ...patch })
  }

  return (
    <aside className="w-full sm:w-56 shrink-0 space-y-4" aria-label="Search filters">
      <div>
        <label htmlFor="filter-category" className="block text-xs font-medium text-neutral-600 mb-1">
          Category
        </label>
        <select
          id="filter-category"
          className="w-full border border-neutral-300 rounded px-2 py-1.5 text-sm"
          value={filters.category ?? ''}
          onChange={(e) => update({ category: e.target.value || null })}
        >
          <option value="">All categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label htmlFor="filter-color" className="block text-xs font-medium text-neutral-600 mb-1">
          Color
        </label>
        <input
          id="filter-color"
          type="text"
          placeholder="e.g. black"
          className="w-full border border-neutral-300 rounded px-2 py-1.5 text-sm"
          value={filters.color ?? ''}
          onChange={(e) => update({ color: e.target.value || null })}
        />
      </div>

      <div>
        <label htmlFor="filter-brand" className="block text-xs font-medium text-neutral-600 mb-1">
          Brand
        </label>
        <input
          id="filter-brand"
          type="text"
          placeholder="e.g. Verve Athletic"
          className="w-full border border-neutral-300 rounded px-2 py-1.5 text-sm"
          value={filters.brand ?? ''}
          onChange={(e) => update({ brand: e.target.value || null })}
        />
      </div>

      <fieldset>
        <legend className="block text-xs font-medium text-neutral-600 mb-1">Price range (₹)</legend>
        <div className="flex gap-2">
          <label className="sr-only" htmlFor="filter-price-min">
            Minimum price
          </label>
          <input
            id="filter-price-min"
            type="number"
            min={0}
            placeholder="Min"
            className="w-1/2 border border-neutral-300 rounded px-2 py-1.5 text-sm"
            value={filters.price_min ?? ''}
            onChange={(e) =>
              update({ price_min: e.target.value ? Number(e.target.value) : null })
            }
          />
          <label className="sr-only" htmlFor="filter-price-max">
            Maximum price
          </label>
          <input
            id="filter-price-max"
            type="number"
            min={0}
            placeholder="Max"
            className="w-1/2 border border-neutral-300 rounded px-2 py-1.5 text-sm"
            value={filters.price_max ?? ''}
            onChange={(e) =>
              update({ price_max: e.target.value ? Number(e.target.value) : null })
            }
          />
        </div>
      </fieldset>

      <div>
        <label htmlFor="filter-occasion" className="block text-xs font-medium text-neutral-600 mb-1">
          Occasion
        </label>
        <input
          id="filter-occasion"
          type="text"
          placeholder="e.g. party"
          className="w-full border border-neutral-300 rounded px-2 py-1.5 text-sm"
          value={filters.occasion ?? ''}
          onChange={(e) => update({ occasion: e.target.value || null })}
        />
      </div>

      <div>
        <label htmlFor="filter-discount" className="block text-xs font-medium text-neutral-600 mb-1">
          Minimum discount (%)
        </label>
        <input
          id="filter-discount"
          type="number"
          min={0}
          max={100}
          className="w-full border border-neutral-300 rounded px-2 py-1.5 text-sm"
          value={filters.discount_min ?? ''}
          onChange={(e) =>
            update({ discount_min: e.target.value ? Number(e.target.value) : null })
          }
        />
      </div>

      <div className="flex items-center gap-2">
        <input
          id="filter-availability"
          type="checkbox"
          checked={filters.availability_only ?? true}
          onChange={(e) => update({ availability_only: e.target.checked })}
        />
        <label htmlFor="filter-availability" className="text-sm text-neutral-700">
          In stock only
        </label>
      </div>
    </aside>
  )
}

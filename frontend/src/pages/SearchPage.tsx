import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { searchProducts, ApiError } from '../api/client'
import { useSessionId } from '../hooks/useSessionId'
import { FiltersPanel } from '../components/FiltersPanel'
import { SortDropdown } from '../components/SortDropdown'
import { PaginationBar } from '../components/PaginationBar'
import { ProductCard } from '../components/ProductCard'
import { IntentPanel } from '../components/IntentPanel'
import { RetrievalModeToggle } from '../components/RetrievalModeToggle'
import { SearchInput } from '../components/SearchInput'
import { DemoPersonaSelector } from '../components/DemoPersonaSelector'
import { useDemoUser } from '../hooks/useDemoUser'
import type { SearchFilters, SortOption, RetrievalMode } from '../types/search'

export function SearchPage() {
  const [params, setParams] = useSearchParams()
  const sessionId = useSessionId()

  const query = params.get('q') ?? ''
  const sort = (params.get('sort') as SortOption) ?? 'relevance'
  const page = Number(params.get('page') ?? '1')
  // Use hybrid search in the UI while the API retains its baseline default.
  const retrievalMode = (params.get('mode') as RetrievalMode) ?? 'hybrid'
  const userId = params.get('user_id') ?? ''
  const [, setDemoUserId] = useDemoUser()

  const filters: SearchFilters = useMemo(
    () => ({
      category: params.get('category'),
      brand: params.get('brand'),
      color: params.get('color'),
      fit: params.get('fit'),
      size: params.get('size'),
      occasion: params.get('occasion'),
      gender: params.get('gender'),
      price_min: params.get('price_min') ? Number(params.get('price_min')) : null,
      price_max: params.get('price_max') ? Number(params.get('price_max')) : null,
      discount_min: params.get('discount_min') ? Number(params.get('discount_min')) : null,
      availability_only: params.get('availability_only') !== 'false',
    }),
    [params],
  )

  function updateParams(patch: Record<string, string | number | null | undefined>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(patch)) {
      if (value === null || value === undefined || value === '') {
        next.delete(key)
      } else {
        next.set(key, String(value))
      }
    }
    setParams(next)
  }

  function handleFiltersChange(next: SearchFilters) {
    updateParams({
      category: next.category,
      brand: next.brand,
      color: next.color,
      fit: next.fit,
      size: next.size,
      occasion: next.occasion,
      gender: next.gender,
      price_min: next.price_min,
      price_max: next.price_max,
      discount_min: next.discount_min,
      availability_only: next.availability_only === false ? 'false' : null,
      page: 1, // changing filters resets to page 1
    })
  }

  const { data, isLoading, isError, error, isFetching } = useQuery({
    queryKey: ['search', query, filters, sort, page, retrievalMode, userId],
    queryFn: () =>
      searchProducts({
        query,
        filters,
        sort,
        page,
        page_size: 20,
        session_id: sessionId,
        user_id: userId || null,
        retrieval_mode: retrievalMode,
        debug: true, // shows the "Understood as" panel for product/demo transparency
      }),
  })

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <form
        role="search"
        className="mb-4 flex gap-2"
        onSubmit={(e) => e.preventDefault()}
      >
        <SearchInput
          initialValue={query}
          userId={userId || null}
          sessionId={sessionId}
          onSubmit={(text) => updateParams({ q: text, page: 1 })}
        />
        <button
          type="button"
          onClick={() => {
            const input = document.getElementById('search-input') as HTMLInputElement | null
            updateParams({ q: input?.value ?? query, page: 1 })
          }}
          className="px-4 py-2 bg-neutral-900 text-white text-sm rounded hover:bg-neutral-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-neutral-900"
        >
          Search
        </button>
      </form>

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <RetrievalModeToggle
          value={retrievalMode}
          onChange={(mode) => updateParams({ mode, page: 1 })}
        />
        <DemoPersonaSelector
          value={userId}
          onChange={(uid) => {
            updateParams({ user_id: uid || null, page: 1 })
            setDemoUserId(uid)
          }}
        />
      </div>

      <div className="flex flex-col sm:flex-row gap-6">
        <FiltersPanel filters={filters} onChange={handleFiltersChange} />

        <div className="flex-1">
          {data?.intent && <IntentPanel intent={data.intent} />}
          <div className="flex items-center justify-between mb-4">
            <p className="text-sm text-neutral-600" aria-live="polite">
              {isLoading
                ? 'Searching…'
                : data
                  ? `${data.pagination.total_results} result${data.pagination.total_results === 1 ? '' : 's'}`
                  : null}
            </p>
            <SortDropdown
              value={sort}
              onChange={(v) => updateParams({ sort: v, page: 1 })}
            />
          </div>

          {isLoading && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4" aria-busy="true">
              {Array.from({ length: 8 }).map((_, i) => (
                <div key={i} className="animate-pulse rounded-lg bg-neutral-100 aspect-[3/4]" />
              ))}
            </div>
          )}

          {isError && (
            <div role="alert" className="text-center py-16 text-red-700">
              <p className="font-medium">Something went wrong.</p>
              <p className="text-sm mt-1">
                {error instanceof ApiError ? error.message : 'Please try your search again.'}
              </p>
            </div>
          )}

          {!isLoading && !isError && data && data.results.length === 0 && (
            <div className="text-center py-16 text-neutral-600">
              <p className="font-medium">No products matched your search.</p>
              <p className="text-sm mt-1">{data.message?.replace(/^No products matched your search\.\s*/i, '') || 'Try removing a filter or broadening your query.'}</p>
            </div>
          )}

          {!isLoading && !isError && data && data.results.length > 0 && (
            <>
              <div
                className={`grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4 ${isFetching ? 'opacity-60' : ''}`}
              >
                {data.results.map((product) => (
                  <ProductCard key={product.product_id} product={product} />
                ))}
              </div>
              <PaginationBar
                page={data.pagination.page}
                totalPages={data.pagination.total_pages}
                onChange={(p) => updateParams({ page: p })}
              />
            </>
          )}
        </div>
      </div>
    </div>
  )
}

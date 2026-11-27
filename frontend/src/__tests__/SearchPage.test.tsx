import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { SearchPage } from '../pages/SearchPage'
import * as apiClient from '../api/client'
import type { SearchResponse } from '../types/search'

function renderWithProviders(ui: React.ReactElement, route = '/search') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}

const SAMPLE_RESPONSE: SearchResponse = {
  query: 'black shirt',
  results: [
    {
      product_id: 'P001',
      brand: 'TestBrand',
      title: 'Black Oxford Shirt',
      category: 'shirts',
      subcategory: 'Oxford Shirt',
      color: 'black',
      fit: 'regular',
      price: 1200,
      discount: 10,
      rating: 4.5,
      availability: true,
      image_url: null,
      baseline_score: 0.8,
    },
  ],
  pagination: { page: 1, page_size: 20, total_results: 1, total_pages: 1 },
  search_metadata: {
    search_type: 'baseline',
    search_version: 'baseline_v1',
    latency_ms: 5,
    result_count: 1,
    query_processed: 'black shirt',
    used_trigram_fallback: false,
    retrieval_mode: 'hybrid',
  },
  message: null,
}

describe('SearchPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('shows a loading state while the search request is in flight', async () => {
    vi.spyOn(apiClient, 'searchProducts').mockImplementation(
      () => new Promise(() => {}), // never resolves
    )
    renderWithProviders(<SearchPage />, '/search?q=black+shirt')
    expect(screen.getByText(/searching/i)).toBeInTheDocument()
  })

  it('renders results once the search resolves', async () => {
    vi.spyOn(apiClient, 'searchProducts').mockResolvedValue(SAMPLE_RESPONSE)
    renderWithProviders(<SearchPage />, '/search?q=black+shirt')
    await waitFor(() => expect(screen.getByText('Black Oxford Shirt')).toBeInTheDocument())
    expect(screen.getByText('1 result')).toBeInTheDocument()
  })

  it('shows the zero-result state with guidance message', async () => {
    vi.spyOn(apiClient, 'searchProducts').mockResolvedValue({
      ...SAMPLE_RESPONSE,
      results: [],
      pagination: { page: 1, page_size: 20, total_results: 0, total_pages: 0 },
      message: 'No products matched your search. Try removing a filter or using a broader query.',
    })
    renderWithProviders(<SearchPage />, '/search?q=purple+leather+astronaut+shoes')
    await waitFor(() =>
      expect(screen.getByText('No products matched your search.', { selector: 'p.font-medium' })).toBeInTheDocument(),
    )
  })

  it('shows an error state when the search request fails', async () => {
    vi.spyOn(apiClient, 'searchProducts').mockRejectedValue(
      new apiClient.ApiError('Search failed. Please try again.', 500),
    )
    renderWithProviders(<SearchPage />, '/search?q=shirt')
    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    expect(screen.getByText(/something went wrong/i)).toBeInTheDocument()
  })

  it('submits a new query via the search form', async () => {
    const spy = vi.spyOn(apiClient, 'searchProducts').mockResolvedValue(SAMPLE_RESPONSE)
    renderWithProviders(<SearchPage />, '/search')
    const input = screen.getByLabelText(/search for fashion products/i)
    await userEvent.type(input, 'black shirt')
    await userEvent.click(screen.getByRole('button', { name: /search/i }))
    await waitFor(() => expect(spy).toHaveBeenCalled())
    const lastCall = spy.mock.calls.at(-1)?.[0]
    expect(lastCall?.query).toBe('black shirt')
  })

  it('applies a category filter', async () => {
    const spy = vi.spyOn(apiClient, 'searchProducts').mockResolvedValue(SAMPLE_RESPONSE)
    renderWithProviders(<SearchPage />, '/search?q=shirt')
    await waitFor(() => expect(spy).toHaveBeenCalled())
    const select = screen.getByLabelText(/^category$/i)
    await userEvent.selectOptions(select, 'jeans')
    await waitFor(() => {
      const lastCall = spy.mock.calls.at(-1)?.[0]
      expect(lastCall?.filters?.category).toBe('jeans')
    })
  })

  it('changes sort order', async () => {
    const spy = vi.spyOn(apiClient, 'searchProducts').mockResolvedValue(SAMPLE_RESPONSE)
    renderWithProviders(<SearchPage />, '/search?q=shirt')
    await waitFor(() => expect(spy).toHaveBeenCalled())
    const select = screen.getByLabelText(/sort by/i)
    await userEvent.selectOptions(select, 'price_asc')
    await waitFor(() => {
      const lastCall = spy.mock.calls.at(-1)?.[0]
      expect(lastCall?.sort).toBe('price_asc')
    })
  })

  it('navigates to the next page via pagination', async () => {
    const spy = vi.spyOn(apiClient, 'searchProducts').mockResolvedValue({
      ...SAMPLE_RESPONSE,
      pagination: { page: 1, page_size: 20, total_results: 40, total_pages: 2 },
    })
    renderWithProviders(<SearchPage />, '/search?q=shirt')
    await waitFor(() => expect(screen.getByText(/page 1 of 2/i)).toBeInTheDocument())
    await userEvent.click(screen.getByRole('button', { name: /next/i }))
    await waitFor(() => {
      const lastCall = spy.mock.calls.at(-1)?.[0]
      expect(lastCall?.page).toBe(2)
    })
  })

  it('links each product card to its detail page', async () => {
    vi.spyOn(apiClient, 'searchProducts').mockResolvedValue(SAMPLE_RESPONSE)
    renderWithProviders(<SearchPage />, '/search?q=black+shirt')
    await waitFor(() => expect(screen.getByText('Black Oxford Shirt')).toBeInTheDocument())
    const link = screen.getByRole('link', { name: /view details for black oxford shirt/i })
    expect(link).toHaveAttribute('href', '/product/P001')
  })
})

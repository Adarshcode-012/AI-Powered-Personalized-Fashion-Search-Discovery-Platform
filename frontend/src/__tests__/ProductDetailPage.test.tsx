import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ProductDetailPage } from '../pages/ProductDetailPage'
import * as apiClient from '../api/client'
import type { ProductDetail } from '../types/search'

function renderWithProviders(productId: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[`/product/${productId}`]}>
        <Routes>
          <Route path="/product/:productId" element={<ProductDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const SAMPLE_PRODUCT: ProductDetail = {
  product_id: 'P001',
  brand: 'TestBrand',
  title: 'Black Oxford Shirt',
  description: 'A great shirt.',
  category: 'shirts',
  subcategory: 'Oxford Shirt',
  color: 'black',
  fit: 'regular',
  size: 'M',
  material: 'cotton',
  occasion: 'formal',
  style: 'classic',
  gender: 'men',
  season: 'all-season',
  price: 1200,
  discount: 10,
  rating: 4.5,
  availability: true,
  image_url: null,
}

describe('ProductDetailPage', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('shows product details once loaded', async () => {
    vi.spyOn(apiClient, 'getProduct').mockResolvedValue(SAMPLE_PRODUCT)
    renderWithProviders('P001')
    await waitFor(() => expect(screen.getByText('Black Oxford Shirt')).toBeInTheDocument())
    expect(screen.getByText('In stock')).toBeInTheDocument()
    expect(screen.getByText(/10% off/)).toBeInTheDocument()
  })

  it('shows a 404 message for a missing product', async () => {
    vi.spyOn(apiClient, 'getProduct').mockRejectedValue(
      new apiClient.ApiError('Product not found.', 404),
    )
    renderWithProviders('DOES_NOT_EXIST')
    await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
    expect(screen.getByText(/could not be found/i)).toBeInTheDocument()
  })
})

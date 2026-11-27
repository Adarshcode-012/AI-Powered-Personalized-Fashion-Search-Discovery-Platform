// Keep these types in sync with the backend search schemas.

export type RetrievalMode = 'baseline' | 'ai' | 'hybrid'

export interface QueryIntent {
  category?: string | null
  subcategory?: string | null
  brand?: string | null
  color?: string | null
  fit?: string | null
  size?: string | null
  material?: string | null
  occasion?: string | null
  gender?: string | null
  price_min?: number | null
  price_max?: number | null
  discount?: number | null
  style?: string | null
  season?: string | null
}

export interface SearchFilters {
  category?: string | null
  brand?: string | null
  color?: string | null
  fit?: string | null
  size?: string | null
  occasion?: string | null
  gender?: string | null
  price_min?: number | null
  price_max?: number | null
  discount_min?: number | null
  availability_only?: boolean
}

export type SortOption = 'relevance' | 'price_asc' | 'price_desc' | 'rating' | 'popularity'

export interface SearchRequest {
  user_id?: string | null
  session_id?: string | null
  query: string
  filters?: SearchFilters
  sort?: SortOption
  page?: number
  page_size?: number
  retrieval_mode?: RetrievalMode
  debug?: boolean
}

export interface ProductResult {
  product_id: string
  brand: string | null
  title: string
  category: string
  subcategory: string | null
  color: string | null
  fit: string | null
  price: number
  discount: number | null
  rating: number | null
  availability: boolean
  image_url: string | null
  baseline_score: number | null
  retrieval_method?: string | null
  explanations?: string[]
  score_breakdown?: Record<string, number> | null
}

export interface Pagination {
  page: number
  page_size: number
  total_results: number
  total_pages: number
}

export interface SearchMetadata {
  search_type: string
  search_version: string
  latency_ms: number
  result_count: number
  query_processed: string
  used_trigram_fallback: boolean
  retrieval_mode: RetrievalMode
  parser_type?: string | null
  query_understanding_latency_ms?: number | null
  retrieval_latency_ms?: number | null
}

export interface SearchResponse {
  query: string
  results: ProductResult[]
  pagination: Pagination
  search_metadata: SearchMetadata
  message?: string | null
  intent?: QueryIntent | null
}

export interface ProductDetail {
  product_id: string
  brand: string | null
  title: string
  description: string | null
  category: string
  subcategory: string | null
  color: string | null
  fit: string | null
  size: string | null
  material: string | null
  occasion: string | null
  style: string | null
  gender: string | null
  season: string | null
  price: number
  discount: number | null
  rating: number | null
  availability: boolean
  image_url: string | null
}

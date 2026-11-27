import { BrowserRouter, Routes, Route, Navigate, Link } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { SearchPage } from './pages/SearchPage'
import { ProductDetailPage } from './pages/ProductDetailPage'
import { AnalyticsDashboardPage } from './pages/AnalyticsDashboardPage'
import { ExperimentsPage } from './pages/ExperimentsPage'
import { WishlistPage } from './pages/WishlistPage'
import { ProfilePage } from './pages/ProfilePage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10_000,
    },
  },
})

function Header() {
  return (
    <header className="border-b border-neutral-200">
      <div className="max-w-6xl mx-auto px-4 py-3 flex items-center justify-between">
        <Link to="/search" className="text-lg font-semibold text-neutral-900">
          StyleSearch AI
        </Link>
        <nav className="flex gap-4">
          <Link to="/wishlist" className="text-sm text-neutral-500 hover:text-neutral-900">
            Wishlist
          </Link>
          <Link to="/profile" className="text-sm text-neutral-500 hover:text-neutral-900">
            Profile
          </Link>
          <Link to="/analytics" className="text-sm text-neutral-500 hover:text-neutral-900">
            Analytics
          </Link>
          <Link to="/experiments" className="text-sm text-neutral-500 hover:text-neutral-900">
            Experiments
          </Link>
        </nav>
      </div>
    </header>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Header />
        <Routes>
          <Route path="/" element={<Navigate to="/search" replace />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/product/:productId" element={<ProductDetailPage />} />
          <Route path="/wishlist" element={<WishlistPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/analytics" element={<AnalyticsDashboardPage />} />
          <Route path="/experiments" element={<ExperimentsPage />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}

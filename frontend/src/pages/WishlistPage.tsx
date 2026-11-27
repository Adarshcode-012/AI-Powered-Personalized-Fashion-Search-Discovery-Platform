import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getWishlist } from '../api/eventsClient'
import { useDemoUser } from '../hooks/useDemoUser'
import { DemoPersonaSelector } from '../components/DemoPersonaSelector'
import { ProductImage } from '../components/ProductImage'

export function WishlistPage() {
  const [demoUserId, setDemoUserId] = useDemoUser()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['wishlist', demoUserId],
    queryFn: () => getWishlist(demoUserId),
    enabled: Boolean(demoUserId),
  })

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold text-neutral-900">Wishlist</h1>
        <DemoPersonaSelector value={demoUserId} onChange={setDemoUserId} />
      </div>

      {!demoUserId && (
        <p className="text-sm text-neutral-500">
          Select a demo persona above to view their wishlist.
        </p>
      )}
      {isLoading && demoUserId && <p className="text-sm text-neutral-500">Loading…</p>}
      {isError && <p className="text-sm text-red-600">Could not load wishlist.</p>}

      {data && data.items.length === 0 && (
        <p className="text-sm text-neutral-400">
          {demoUserId} hasn't wishlisted anything yet — try adding a product from its
          detail page.
        </p>
      )}

      {data && data.items.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
          {data.items.map((item) => (
            <Link
              key={item.product_id}
              to={`/product/${item.product_id}`}
              className="border border-neutral-200 rounded-lg p-3 hover:border-neutral-400"
            >
              <div className="aspect-[3/4] bg-neutral-100 rounded mb-2 overflow-hidden">
                <ProductImage
                  url={item.image_url}
                  title={item.title}
                  subcategory={item.subcategory}
                  color={item.color}
                  loading="lazy"
                />
              </div>
              <p className="text-xs text-neutral-500">{item.brand}</p>
              <p className="text-sm text-neutral-900">{item.title}</p>
              <p className="text-sm font-medium">₹{item.price.toFixed(0)}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

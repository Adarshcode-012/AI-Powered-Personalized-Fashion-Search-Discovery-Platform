import { Link, useParams } from 'react-router-dom'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getProduct, ApiError } from '../api/client'
import { recordEvent, getWishlist } from '../api/eventsClient'
import { useSessionId } from '../hooks/useSessionId'
import { useDemoUser } from '../hooks/useDemoUser'

export function ProductDetailPage() {
  const { productId } = useParams<{ productId: string }>()
  const sessionId = useSessionId()
  const [demoUserId] = useDemoUser()
  const [wishlistBusy, setWishlistBusy] = useState(false)
  const [wishlistError, setWishlistError] = useState<string | null>(null)

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['product', productId],
    queryFn: () => getProduct(productId as string),
    enabled: Boolean(productId),
  })

  const { data: wishlist, refetch: refetchWishlist } = useQuery({
    queryKey: ['wishlist', demoUserId],
    queryFn: () => getWishlist(demoUserId),
    enabled: Boolean(demoUserId),
  })
  const isWishlisted = Boolean(
    wishlist?.items.some((item) => item.product_id === productId),
  )

  async function toggleWishlist() {
    if (!demoUserId || !productId) return
    setWishlistBusy(true)
    setWishlistError(null)
    try {
      await recordEvent({
        event_type: 'wishlist',
        session_id: sessionId,
        user_id: demoUserId,
        product_id: productId,
        metadata: { action: isWishlisted ? 'remove' : 'add' },
      })
      await refetchWishlist()
    } catch {
      setWishlistError('Could not update wishlist. Please try again.')
    } finally {
      setWishlistBusy(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-6">
      <Link to="/search" className="text-sm text-neutral-600 hover:underline">
        ← Back to search
      </Link>

      {isLoading && (
        <div className="mt-6 grid sm:grid-cols-2 gap-8 animate-pulse" aria-busy="true">
          <div className="aspect-[3/4] bg-neutral-100 rounded-lg" />
          <div className="space-y-3">
            <div className="h-4 bg-neutral-100 rounded w-1/3" />
            <div className="h-6 bg-neutral-100 rounded w-2/3" />
            <div className="h-4 bg-neutral-100 rounded w-1/4" />
          </div>
        </div>
      )}

      {isError && (
        <div role="alert" className="mt-6 text-center py-16 text-red-700">
          <p className="font-medium">
            {error instanceof ApiError && error.status === 404
              ? 'This product could not be found.'
              : 'Something went wrong loading this product.'}
          </p>
          <Link to="/search" className="text-sm underline mt-2 inline-block">
            Back to search
          </Link>
        </div>
      )}

      {!isLoading && !isError && data && (
        <div className="mt-6 grid sm:grid-cols-2 gap-8">
          <div className="aspect-[3/4] bg-neutral-100 rounded-lg overflow-hidden">
            {data.image_url ? (
              <img src={data.image_url} alt={data.title} className="w-full h-full object-cover" />
            ) : (
              <div className="w-full h-full flex items-center justify-center text-neutral-400 text-sm">
                No image available
              </div>
            )}
          </div>

          <div>
            {data.brand && <p className="text-sm text-neutral-500">{data.brand}</p>}
            <h1 className="text-2xl font-semibold text-neutral-900">{data.title}</h1>

            <div className="mt-2 flex items-baseline gap-2">
              {data.discount && data.discount > 0 ? (
                <>
                  <span className="text-xl font-semibold">
                    ₹{(data.price * (1 - data.discount / 100)).toFixed(0)}
                  </span>
                  <span className="text-sm text-neutral-400 line-through">
                    ₹{data.price.toFixed(0)}
                  </span>
                  <span className="text-sm text-green-700">{data.discount}% off</span>
                </>
              ) : (
                <span className="text-xl font-semibold">₹{data.price.toFixed(0)}</span>
              )}
            </div>

            {data.rating !== null && (
              <p className="mt-1 text-sm text-neutral-600">★ {data.rating.toFixed(1)}</p>
            )}

            <p className={`mt-2 text-sm ${data.availability ? 'text-green-700' : 'text-neutral-500'}`}>
              {data.availability ? 'In stock' : 'Out of stock'}
            </p>

            {demoUserId ? (
              <button
                onClick={toggleWishlist}
                disabled={wishlistBusy}
                aria-pressed={isWishlisted}
                className={`mt-3 text-sm px-4 py-1.5 rounded border ${
                  isWishlisted
                    ? 'bg-neutral-900 text-white border-neutral-900'
                    : 'border-neutral-300 hover:bg-neutral-50'
                }`}
              >
                {isWishlisted ? '♥ In wishlist — remove' : '♡ Add to wishlist'}
              </button>
            ) : (
              <p className="mt-3 text-xs text-neutral-400">
                Select a demo persona from search to try the wishlist.
              </p>
            )}
            {wishlistError && <p className="mt-1 text-xs text-red-600">{wishlistError}</p>}

            {data.description && (
              <p className="mt-4 text-sm text-neutral-700">{data.description}</p>
            )}

            <dl className="mt-4 grid grid-cols-2 gap-2 text-sm">
              {data.category && (
                <>
                  <dt className="text-neutral-500">Category</dt>
                  <dd>{data.category}</dd>
                </>
              )}
              {data.color && (
                <>
                  <dt className="text-neutral-500">Color</dt>
                  <dd>{data.color}</dd>
                </>
              )}
              {data.fit && (
                <>
                  <dt className="text-neutral-500">Fit</dt>
                  <dd>{data.fit}</dd>
                </>
              )}
              {data.size && (
                <>
                  <dt className="text-neutral-500">Size</dt>
                  <dd>{data.size}</dd>
                </>
              )}
              {data.material && (
                <>
                  <dt className="text-neutral-500">Material</dt>
                  <dd>{data.material}</dd>
                </>
              )}
              {data.occasion && (
                <>
                  <dt className="text-neutral-500">Occasion</dt>
                  <dd>{data.occasion}</dd>
                </>
              )}
            </dl>
          </div>
        </div>
      )}
    </div>
  )
}

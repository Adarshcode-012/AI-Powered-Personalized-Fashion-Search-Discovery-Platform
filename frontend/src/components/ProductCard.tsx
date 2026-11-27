import { Link } from 'react-router-dom'
import type { ProductResult } from '../types/search'
import { ProductImage } from './ProductImage'

export function ProductCard({ product }: { product: ProductResult }) {
  const discountedPrice =
    product.discount && product.discount > 0
      ? product.price * (1 - product.discount / 100)
      : null

  return (
    <Link
      to={`/product/${product.product_id}`}
      className="group block rounded-lg border border-neutral-200 overflow-hidden hover:shadow-md transition-shadow focus:outline-none focus-visible:ring-2 focus-visible:ring-neutral-900"
      aria-label={`View details for ${product.title}`}
    >
      <div className="relative aspect-[3/4] bg-neutral-100 overflow-hidden">
        {!product.availability && (
          <span className="absolute left-2 top-2 bg-neutral-900 text-white text-xs px-2 py-1 rounded">
            Out of stock
          </span>
        )}
        <ProductImage
          url={product.image_url}
          title={product.title}
          subcategory={product.subcategory}
          color={product.color}
          loading="lazy"
        />
      </div>
      <div className="p-3">
        {product.brand && (
          <p className="text-xs text-neutral-500 truncate">{product.brand}</p>
        )}
        <h3 className="text-sm font-medium text-neutral-900 truncate">{product.title}</h3>
        <div className="mt-1 flex items-baseline gap-2">
          {discountedPrice !== null ? (
            <>
              <span className="text-sm font-semibold">₹{discountedPrice.toFixed(0)}</span>
              <span className="text-xs text-neutral-400 line-through">
                ₹{product.price.toFixed(0)}
              </span>
              <span className="text-xs text-green-700">{product.discount}% off</span>
            </>
          ) : (
            <span className="text-sm font-semibold">₹{product.price.toFixed(0)}</span>
          )}
        </div>
        {product.rating !== null && (
          <p className="text-xs text-neutral-500 mt-1" aria-label={`Rated ${product.rating} out of 5`}>
            ★ {product.rating.toFixed(1)}
          </p>
        )}
        {product.explanations && product.explanations.length > 0 && (
          <p className="text-xs text-neutral-400 mt-1 truncate" title={product.explanations.join(' · ')}>
            {product.explanations[0]}
          </p>
        )}
      </div>
    </Link>
  )
}

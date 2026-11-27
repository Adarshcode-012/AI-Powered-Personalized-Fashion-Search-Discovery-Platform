const catalogSheets = {
  tops: [
    'denim shirt', 'flannel shirt', 'linen shirt', 'oxford shirt',
    'crew neck tee', 'graphic tee', 'henley tee', 'v-neck tee',
    'cropped hoodie', 'oversized hoodie', 'pullover hoodie', 'zip hoodie',
    'blazer', 'bomber jacket', 'denim jacket', 'windbreaker',
  ],
  clothing: [
    'bootcut jeans', 'relaxed jeans', 'slim jeans', 'straight jeans',
    'cargo trousers', 'chinos', 'formal trousers', 'jogger pants',
    'maxi dress', 'shirt dress', 'slip dress', 'wrap dress',
    'a-line skirt', 'denim skirt', 'midi skirt', 'pleated skirt',
  ],
  footwear: [
    'canvas sneakers', 'chunky sneakers', 'court sneakers', 'running sneakers',
    'boots', 'derby shoes', 'loafers', 'oxford shoes',
    'flip-flops', 'slide sandals', 'sport sandals', 'strappy sandals',
    'canvas backpack', 'cotton cap', 'leather belt', 'wool beanie',
  ],
}

const catalogImages = new Map(
  Object.entries(catalogSheets).flatMap(([sheet, styles]) =>
    styles.map((style, index) => [style, { sheet, index }] as const),
  ),
)

const catalogColors: Record<string, string> = {
  beige: '#c9af92',
  black: '#29292c',
  charcoal: '#49474b',
  cream: '#e8dcc2',
  grey: '#85858a',
  maroon: '#7c2d46',
  mustard: '#bf8b2c',
  navy: '#273956',
  olive: '#70734a',
  rust: '#af5439',
  'sky blue': '#78afd0',
  white: '#e5e5e5',
}

interface ProductImageProps {
  url: string | null
  title: string
  subcategory?: string | null
  color?: string | null
  loading?: 'lazy' | 'eager'
}

export function ProductImage({ url, title, subcategory, color, loading }: ProductImageProps) {
  const isDemoPlaceholder = url && /^https:\/\/picsum\.photos(?:\/|$)/i.test(url)

  if (url && !isDemoPlaceholder) {
    return <img src={url} alt={title} loading={loading} className="h-full w-full object-cover" />
  }

  const image = catalogImages.get(subcategory?.trim().toLowerCase() ?? '')
  if (!image) {
    return (
      <div className="flex h-full items-center justify-center px-2 text-center text-sm text-neutral-600">
        No image available
      </div>
    )
  }

  const sprite = `url(/catalog/${image.sheet}.png)`
  const position = `${(image.index % 4) * 100 / 3}% ${Math.floor(image.index / 4) * 100 / 3}%`
  const swatch = catalogColors[color?.trim().toLowerCase() ?? ''] ?? '#85858a'

  return (
    <div className="grid h-full place-items-center bg-[#f5f3ef]">
      <div
        className="relative aspect-square w-full"
        role="img"
        aria-label={`Illustrative image of ${title}`}
      >
        <div
          className="absolute inset-0 isolate"
          style={{
            backgroundColor: swatch,
            maskImage: sprite,
            maskSize: '400% 400%',
            maskPosition: position,
            maskRepeat: 'no-repeat',
          }}
        >
          <div
            className="absolute inset-0 mix-blend-soft-light"
            style={{
              backgroundImage: sprite,
              backgroundSize: '400% 400%',
              backgroundPosition: position,
              backgroundRepeat: 'no-repeat',
            }}
          />
        </div>
      </div>
    </div>
  )
}

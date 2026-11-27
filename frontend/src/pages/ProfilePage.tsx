import { useQuery } from '@tanstack/react-query'
import { getUserProfile } from '../api/eventsClient'
import { useDemoUser } from '../hooks/useDemoUser'
import { DemoPersonaSelector } from '../components/DemoPersonaSelector'

function AffinityList({ title, affinity }: { title: string; affinity: Record<string, number> }) {
  const entries = Object.entries(affinity).sort((a, b) => b[1] - a[1])
  if (entries.length === 0) return null
  return (
    <div>
      <p className="text-xs text-neutral-500 mb-1">{title}</p>
      <ul className="text-sm space-y-0.5">
        {entries.slice(0, 5).map(([key, score]) => (
          <li key={key} className="flex justify-between">
            <span>{key}</span>
            <span className="text-neutral-400">{score.toFixed(2)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function ProfilePage() {
  const [demoUserId, setDemoUserId] = useDemoUser()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['profile', demoUserId],
    queryFn: () => getUserProfile(demoUserId),
    enabled: Boolean(demoUserId),
  })

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold text-neutral-900">Profile</h1>
        <DemoPersonaSelector value={demoUserId} onChange={setDemoUserId} />
      </div>

      {!demoUserId && (
        <p className="text-sm text-neutral-500">Select a demo persona above.</p>
      )}
      {isLoading && demoUserId && <p className="text-sm text-neutral-500">Loading…</p>}
      {isError && <p className="text-sm text-red-600">Could not load profile.</p>}

      {data && !data.exists && (
        <p className="text-sm text-neutral-400">No profile found for this user.</p>
      )}

      {data && data.exists && (
        <div className="grid sm:grid-cols-2 gap-8">
          <div className="border border-neutral-200 rounded-lg p-4">
            <h2 className="text-sm font-medium text-neutral-900 mb-3">
              Declared preferences
            </h2>
            <dl className="text-sm space-y-2">
              <div>
                <dt className="text-neutral-500 text-xs">Preferred category</dt>
                <dd>{data.declared_category ?? '—'}</dd>
              </div>
              <div>
                <dt className="text-neutral-500 text-xs">Preferred brand</dt>
                <dd>{data.declared_brand ?? '—'}</dd>
              </div>
              <div>
                <dt className="text-neutral-500 text-xs">Preferred colors</dt>
                <dd>{data.declared_colors.join(', ') || '—'}</dd>
              </div>
              <div>
                <dt className="text-neutral-500 text-xs">Preferred fit</dt>
                <dd>{data.declared_fit ?? '—'}</dd>
              </div>
              <div>
                <dt className="text-neutral-500 text-xs">Typical price</dt>
                <dd>
                  {data.declared_average_price != null
                    ? `₹${data.declared_average_price.toFixed(0)}`
                    : '—'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="border border-neutral-200 rounded-lg p-4">
            <h2 className="text-sm font-medium text-neutral-900 mb-1">
              Observed behavior
            </h2>
            <p className="text-xs text-neutral-400 mb-3">
              {data.has_sufficient_history
                ? `Derived from ${data.interaction_count} tracked interactions — this is what personalized ranking actually uses.`
                : `Only ${data.interaction_count} tracked interactions — below the threshold for personalized ranking (cold-start fallback applies instead; see docs/cold-start.md).`}
            </p>
            <div className="space-y-3">
              <AffinityList title="Category affinity" affinity={data.category_affinity} />
              <AffinityList title="Brand affinity" affinity={data.brand_affinity} />
              <AffinityList title="Color affinity" affinity={data.color_affinity} />
              <AffinityList title="Fit affinity" affinity={data.fit_affinity} />
              {data.observed_price_point != null && (
                <div>
                  <p className="text-xs text-neutral-500 mb-1">Observed price point</p>
                  <p className="text-sm">₹{data.observed_price_point.toFixed(0)}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

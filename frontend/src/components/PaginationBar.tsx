interface PaginationBarProps {
  page: number
  totalPages: number
  onChange: (page: number) => void
}

export function PaginationBar({ page, totalPages, onChange }: PaginationBarProps) {
  if (totalPages <= 1) return null

  return (
    <nav className="flex items-center justify-center gap-3 mt-6" aria-label="Search results pages">
      <button
        type="button"
        className="px-3 py-1.5 text-sm border border-neutral-300 rounded disabled:opacity-40 disabled:cursor-not-allowed"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
      >
        Previous
      </button>
      <span className="text-sm text-neutral-600">
        Page {page} of {totalPages}
      </span>
      <button
        type="button"
        className="px-3 py-1.5 text-sm border border-neutral-300 rounded disabled:opacity-40 disabled:cursor-not-allowed"
        onClick={() => onChange(page + 1)}
        disabled={page >= totalPages}
      >
        Next
      </button>
    </nav>
  )
}

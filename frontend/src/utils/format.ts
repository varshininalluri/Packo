export function formatLevel(level?: string | null): string {
  if (!level) return '—'
  return level.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function levelBadgeColor(level?: string | null): string {
  switch (level) {
    case 'very_high':
      return 'bg-emerald-100 text-emerald-900 border-emerald-200'
    case 'high':
      return 'bg-teal-100 text-teal-900 border-teal-200'
    case 'medium_high':
    case 'medium':
      return 'bg-amber-50 text-amber-800 border-amber-200'
    case 'low':
    case 'very_low':
      return 'bg-slate-100 text-slate-700 border-slate-200'
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200'
  }
}

export function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return iso
  }
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function costTierLabel(tier?: string): string {
  return formatLevel(tier || 'medium')
}

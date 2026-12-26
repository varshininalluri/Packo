import { Loader2 } from 'lucide-react'

export function LoadingSpinner({ label = 'Loading...' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-slate-600">
      <Loader2 className="h-7 w-7 animate-spin text-[#14532d]" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  )
}

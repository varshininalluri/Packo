import { ShieldCheck } from 'lucide-react'

export function BrandLogo({ dark = false, compact = false }: { dark?: boolean; compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#14532d] text-white shadow-sm">
        <ShieldCheck className="h-5 w-5" />
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className={`text-sm font-bold tracking-tight ${dark ? 'text-white' : 'text-slate-900'}`}>
            PackSense <span className="text-[#0f766e]">AI</span>
          </div>
          <div className={`text-[10px] font-medium uppercase tracking-wider ${dark ? 'text-emerald-200' : 'text-slate-500'}`}>
            Food Packaging Intelligence
          </div>
        </div>
      )}
    </div>
  )
}

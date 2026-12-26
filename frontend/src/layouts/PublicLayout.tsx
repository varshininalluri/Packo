import { Link, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { BrandLogo } from '../components/BrandLogo'

export function PublicLayout() {
  const { user } = useAuth()
  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
          <Link to="/">
            <BrandLogo />
          </Link>
          <nav className="hidden lg:flex items-center gap-6 text-sm font-medium text-slate-600 whitespace-nowrap">
            <a href="/#how-it-works" className="hover:text-[#14532d] transition">How It Works</a>
            <a href="/#features" className="hover:text-[#14532d] transition">Features</a>
            <a href="/#categories" className="hover:text-[#14532d] transition">Food Categories</a>
            <Link to="/materials" className="hover:text-[#14532d] transition">Materials Database</Link>
          </nav>
          <div className="flex items-center gap-2 shrink-0">
            {user ? (
              <Link
                to="/app/dashboard"
                className="whitespace-nowrap rounded-lg bg-[#14532d] px-4 py-2 text-sm font-semibold text-white hover:bg-[#166534] transition"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="whitespace-nowrap rounded-lg border border-slate-300 px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 transition"
                >
                  Log in
                </Link>
                <Link
                  to="/register"
                  className="whitespace-nowrap rounded-lg bg-[#14532d] px-3.5 py-2 text-sm font-semibold text-white hover:bg-[#166534] transition"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <div className="grid gap-8 md:grid-cols-4">
            <div className="md:col-span-2">
              <BrandLogo />
              <p className="mt-3 max-w-md text-sm text-slate-600">
                AI-powered food packaging decision-support platform combining food-science rules,
                sourced barrier property databases, MAP analysis, shelf-life estimation, sustainability,
                and cost evaluation.
              </p>
              <p className="mt-3 text-xs text-slate-500">
                Decision-support tool only — not a substitute for laboratory barrier testing, food safety
                challenge trials, or regulatory compliance approval.
              </p>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900">Platform</h4>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                <li><Link to="/materials" className="hover:text-[#14532d]">Materials Database (20)</Link></li>
                <li><Link to="/app/analyze" className="hover:text-[#14532d]">Packaging Analyzer</Link></li>
                <li><Link to="/app/history" className="hover:text-[#14532d]">Analysis History</Link></li>
              </ul>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900">Account & Docs</h4>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                <li><Link to="/login" className="hover:text-[#14532d]">Sign In</Link></li>
                <li><Link to="/register" className="hover:text-[#14532d]">Create Account</Link></li>
                <li><a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="hover:text-[#14532d]">OpenAPI Docs</a></li>
              </ul>
            </div>
          </div>
          <div className="mt-8 border-t border-slate-100 pt-5 text-xs text-slate-500 flex flex-col sm:flex-row items-center justify-between gap-2">
            <span>© {new Date().getFullYear()} PackSense AI — Intelligent Food Packaging Recommendation System.</span>
            <span>Contact: research@packsense.ai</span>
          </div>
        </div>
      </footer>
    </div>
  )
}

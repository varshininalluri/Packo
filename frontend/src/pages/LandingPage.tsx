import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Cpu,
  Database,
  FileDown,
  FlaskConical,
  Leaf,
  Scale,
  ShieldCheck,
  Sprout,
  ThermometerSnowflake,
  Wheat,
} from 'lucide-react'

const FOOD_CATEGORIES = [
  'Fruits',
  'Vegetables',
  'Dairy Products',
  'Meat and Poultry',
  'Fish and Seafood',
  'Bakery Products',
  'Cereals and Grains',
  'Nuts and Oilseeds',
  'Processed Foods',
  'Beverages',
]

const FEATURES = [
  {
    icon: FlaskConical,
    title: 'Hybrid 3-Layer Recommendation Engine',
    desc: 'Combines modular food-science rules, documented material properties, and a scikit-learn ML pipeline—never an ungrounded chatbot.',
  },
  {
    icon: Database,
    title: '20-Material Knowledge Base',
    desc: 'Structured OTR, WVTR, thickness, tensile, sealability, and food-contact records with units, test conditions, ranges, and literature citations.',
  },
  {
    icon: Sprout,
    title: 'Modified Atmosphere Packaging (MAP)',
    desc: 'Evaluates fresh produce respiration rate, RQ, passive vs active MAP, micro-perforation needs, and anaerobic fermentation risks.',
  },
  {
    icon: ThermometerSnowflake,
    title: 'Shelf-Life Estimation',
    desc: 'Temperature-dependent Q10 kinetic baselines paired with barrier compatibility factors and explicit validation disclaimers.',
  },
  {
    icon: Leaf,
    title: 'Sustainability & End-of-Life Analysis',
    desc: 'Transparent scoring across recyclability, biodegradability caveats, renewable content, weight efficiency, and reusability.',
  },
  {
    icon: FileDown,
    title: 'Cost Optimization & PDF Reports',
    desc: 'Unit and per-1,000-pack illustrative cost comparisons, budget filtering, and downloadable PDF engineering reports.',
  },
]

export function LandingPage() {
  return (
    <div>
      {/* Hero Section */}
      <section className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-22">
          <div className="grid gap-12 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-[#14532d]">
                <ShieldCheck className="h-3.5 w-3.5" />
                Food Science Rules · Barrier Database · ML Pipeline
              </div>
              <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl leading-[1.12]">
                AI-Powered Intelligent{' '}
                <span className="text-[#14532d]">Food Packaging</span>{' '}
                Recommendation System
              </h1>
              <p className="mt-5 max-w-2xl text-base sm:text-lg text-slate-600 leading-relaxed">
                Select scientifically appropriate packaging materials, barrier specifications,
                MAP strategies, and sustainable alternatives based on food chemistry, respiration,
                storage cold chain, shelf-life targets, and cost constraints.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-lg bg-[#14532d] px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-[#166534] transition"
                >
                  Start Free Analysis
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/materials"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition"
                >
                  Explore 20 Materials
                </Link>
              </div>
              <div className="mt-8 grid grid-cols-3 gap-4 border-t border-slate-100 pt-6 max-w-lg">
                <div>
                  <div className="text-2xl font-bold text-[#14532d]">20</div>
                  <div className="text-xs text-slate-500 font-medium">Packaging Materials</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-[#14532d]">26</div>
                  <div className="text-xs text-slate-500 font-medium">Seeded Commodities</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-[#14532d]">3-Layer</div>
                  <div className="text-xs text-slate-500 font-medium">Hybrid AI Engine</div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="card-surface overflow-hidden border-slate-200 bg-slate-50 p-5">
                <div className="flex items-center justify-between border-b border-slate-200 pb-3">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Sample Decision Output
                  </span>
                  <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-[#14532d]">
                    Top Match
                  </span>
                </div>
                <div className="mt-4 space-y-3">
                  <div className="rounded-lg bg-white border border-slate-200 p-3.5">
                    <div className="flex justify-between text-xs text-slate-500">
                      <span>Commodity</span>
                      <span>Fresh · Chilled (2°C)</span>
                    </div>
                    <div className="mt-1 font-semibold text-slate-900">Fresh Strawberries (91% moisture)</div>
                    <div className="mt-1 text-xs text-slate-600">Respiration: 22 mL O₂/(kg·h) · Target: 8 days</div>
                  </div>
                  <div className="rounded-lg bg-[#ecfdf5] border border-emerald-200 p-3.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-[#14532d]">#1 Micro-Perforated Anti-Fog Film</span>
                      <span className="text-sm font-bold text-[#14532d]">85+ Score</span>
                    </div>
                    <p className="mt-1.5 text-xs text-slate-700">
                      Prevents anaerobic fermentation while preserving chilled humidity. Impermeable foil/cans flagged unsafe for living produce.
                    </p>
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg bg-white border border-slate-200 p-2.5">
                      <div className="text-slate-500">MAP Mode</div>
                      <div className="mt-0.5 font-semibold text-slate-800">Passive EMAP</div>
                    </div>
                    <div className="rounded-lg bg-white border border-slate-200 p-2.5">
                      <div className="text-slate-500">Evidence Status</div>
                      <div className="mt-0.5 font-semibold text-slate-800">Sourced Typical</div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Problem & How it works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-bold uppercase tracking-wider text-[#0f766e]">Why PackSense AI</p>
          <h2 className="mt-2 text-2xl sm:text-3xl font-bold text-slate-900">
            Replacing Guesswork With Transparent Packaging Engineering
          </h2>
          <p className="mt-3 text-sm sm:text-base text-slate-600">
            Poor packaging selection causes premature food spoilage, lipid rancidity, anaerobic decay in fresh
            produce, unnecessary plastic waste, and excessive unit cost. PackSense AI maps food science directly
            to material specifications in three structured layers.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {[
            {
              step: '01',
              title: 'Food & Cold-Chain Profiling',
              desc: 'Enter moisture, fat, pH, water activity, respiration rate, sensitivities, storage temperature, RH, transport handling, budget, and sustainability priorities.',
              icon: Wheat,
            },
            {
              step: '02',
              title: 'Hybrid Rule + ML Evaluation',
              desc: 'Configurable food-science rules filter critical barriers and safety risks, paired with a transparent scikit-learn RandomForest pipeline.',
              icon: Cpu,
            },
            {
              step: '03',
              title: 'Ranked Specs & Validation Plan',
              desc: 'Inspect top 5 recommendations, OTR/WVTR target vs material tables, MAP gas notes, shelf-life estimates, interactive charts, and export a PDF report.',
              icon: BarChart3,
            },
          ].map((s) => {
            const Icon = s.icon
            return (
              <div key={s.step} className="card-surface p-6">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-[#0f766e]">STEP {s.step}</span>
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-50 text-[#14532d]">
                    <Icon className="h-5 w-5" />
                  </div>
                </div>
                <h3 className="mt-4 text-base font-bold text-slate-900">{s.title}</h3>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{s.desc}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* Core Features */}
      <section id="features" className="border-y border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto">
            <p className="text-xs font-bold uppercase tracking-wider text-[#0f766e]">Core Capabilities</p>
            <h2 className="mt-2 text-2xl sm:text-3xl font-bold text-slate-900">
              Built for Food Processors, Farmers, Startups & Researchers
            </h2>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => {
              const Icon = f.icon
              return (
                <div key={f.title} className="rounded-xl border border-slate-200 bg-slate-50/70 p-5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#14532d] text-white">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 text-base font-bold text-slate-900">{f.title}</h3>
                  <p className="mt-2 text-sm text-slate-600 leading-relaxed">{f.desc}</p>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* Supported Categories + Benefits */}
      <section id="categories" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-2 lg:items-start">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-[#0f766e]">Coverage</p>
            <h2 className="mt-2 text-2xl font-bold text-slate-900">10 Supported Food Categories</h2>
            <p className="mt-2 text-sm text-slate-600">
              Pre-seeded with representative commodities, moisture/fat/pH profiles, respiration data for fresh produce,
              and Q10 degradation references.
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              {FOOD_CATEGORIES.map((c) => (
                <span
                  key={c}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700"
                >
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#0f766e]" />
                  {c}
                </span>
              ))}
            </div>
          </div>

          <div className="card-surface p-6 bg-white">
            <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <Scale className="h-5 w-5 text-[#14532d]" />
              Benefits for Industry & Sustainability
            </h3>
            <ul className="mt-4 space-y-3 text-sm text-slate-600">
              <li className="flex gap-2.5">
                <CheckCircle2 className="h-4.5 w-4.5 shrink-0 text-[#14532d] mt-0.5" />
                <span><strong>Reduced post-harvest loss:</strong> Matches produce respiration to breathable or micro-perforated films to curb shrinkage and decay.</span>
              </li>
              <li className="flex gap-2.5">
                <CheckCircle2 className="h-4.5 w-4.5 shrink-0 text-[#14532d] mt-0.5" />
                <span><strong>Right-sized barriers:</strong> Avoids over-engineering expensive multilayer foil where recyclable mono-material PE/PP suffices.</span>
              </li>
              <li className="flex gap-2.5">
                <CheckCircle2 className="h-4.5 w-4.5 shrink-0 text-[#14532d] mt-0.5" />
                <span><strong>Honest bio-based guidance:</strong> Flags industrial vs home compostability, barrier gaps, and infrastructure limits before switching.</span>
              </li>
              <li className="flex gap-2.5">
                <CheckCircle2 className="h-4.5 w-4.5 shrink-0 text-[#14532d] mt-0.5" />
                <span><strong>Scientific transparency:</strong> Distinguishes sourced typical ranges, estimated values, unavailable data, and synthetic demo ML signals.</span>
              </li>
            </ul>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="mx-auto max-w-7xl px-4 pb-16 sm:px-6 lg:px-8">
        <div className="rounded-2xl bg-[#14532d] px-6 py-12 text-center text-white sm:px-12">
          <h2 className="text-2xl sm:text-3xl font-bold">Ready to Analyze Your Food Product?</h2>
          <p className="mx-auto mt-3 max-w-xl text-sm text-emerald-100">
            Create an account to save product profiles, compare packaging sessions, view interactive charts,
            and generate PDF engineering reports.
          </p>
          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Link
              to="/register"
              className="rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-[#14532d] hover:bg-emerald-50 transition"
            >
              Create Account
            </Link>
            <Link
              to="/login"
              className="rounded-lg border border-emerald-400 px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#166534] transition"
            >
              Sign In
            </Link>
          </div>
        </div>
      </section>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useForm, type Resolver } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { AlertCircle, FlaskConical, Info, Loader2, Sparkles } from 'lucide-react'
import { extractErrorMessage, foodsApi, recommendationsApi } from '../services/api'
import type { FoodCategory, FoodCommodity } from '../types'

const optNum = z.preprocess(
  (v) => (v === '' || v === null || v === undefined || Number.isNaN(Number(v)) ? undefined : Number(v)),
  z.number().optional()
)

const analysisSchema = z.object({
  food_name: z.string().min(2, 'Enter a food product name (min 2 chars)'),
  food_category: z.string().min(2, 'Select a food category'),
  variety: z.string().optional(),
  processing_condition: z.enum(['fresh', 'processed', 'dried', 'frozen', 'ready-to-eat']),
  product_description: z.string().optional(),
  moisture_content_pct: z.coerce.number().min(0).max(100),
  fat_content_pct: z.coerce.number().min(0).max(100),
  ph_value: z.coerce.number().min(0).max(14),
  water_activity: optNum.refine((v) => v === undefined || (v >= 0 && v <= 1), 'aw must be 0–1'),
  microbial_risk: z.enum(['low', 'medium', 'high']),
  respiration_rate_ml_o2_kg_h: optNum.refine((v) => v === undefined || v >= 0, 'Must be ≥ 0'),
  respiration_rate_ml_co2_kg_h: optNum.refine((v) => v === undefined || v >= 0, 'Must be ≥ 0'),
  oxygen_sensitivity: z.enum(['low', 'medium', 'high']),
  light_sensitivity: z.enum(['low', 'medium', 'high']),
  moisture_sensitivity: z.enum(['low', 'medium', 'high']),
  oxidation_sensitivity: z.enum(['low', 'medium', 'high']),
  desired_shelf_life_days: z.coerce.number().int().min(1).max(3650),
  storage_temp_c: z.coerce.number().min(-40).max(60),
  relative_humidity_pct: z.coerce.number().min(0).max(100),
  storage_type: z.enum(['ambient', 'chilled', 'frozen']),
  exposure_to_sunlight: z.boolean(),
  transport_duration_hours: z.coerce.number().min(0).max(2000),
  transport_type: z.string(),
  mechanical_handling_intensity: z.enum(['low', 'medium', 'high']),
  vibration_impact_exposure: z.enum(['low', 'medium', 'high']),
  preferred_packaging_type: z.string().optional(),
  max_packaging_cost_usd: optNum.refine((v) => v === undefined || v > 0, 'Must be > 0'),
  sustainability_preference: z.enum(['balanced', 'high', 'performance_first']),
  recyclability_requirement: z.boolean(),
  biodegradable_preference: z.boolean(),
  packaging_weight_g: optNum.refine((v) => v === undefined || v > 0, 'Must be > 0'),
  product_mass_kg: optNum.refine((v) => v === undefined || v > 0, 'Must be > 0'),
  headspace_volume_l: optNum.refine((v) => v === undefined || v > 0, 'Must be > 0'),
  package_surface_area_m2: optNum.refine((v) => v === undefined || v > 0, 'Must be > 0'),
  thermal_process_confirmed: z.boolean(),
  thermal_process_type: z.enum(['', 'retort', 'aseptic', 'uht', 'other_validated']).optional(),
  thermal_process_authority: z.string().optional(),
  thermal_process_details: z.string().optional(),
  save_product: z.boolean(),
})

type AnalysisFormValues = z.infer<typeof analysisSchema>

const inputCls =
  'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#14532d] focus:outline-none focus:ring-2 focus:ring-emerald-100'

export function AnalyzePage() {
  const navigate = useNavigate()
  const location = useLocation()
  const presetPayload = (location.state as { presetPayload?: Record<string, unknown> } | null)?.presetPayload

  const [categories, setCategories] = useState<FoodCategory[]>([])
  const [commodities, setCommodities] = useState<FoodCommodity[]>([])
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors },
  } = useForm<AnalysisFormValues>({
    resolver: zodResolver(analysisSchema) as unknown as Resolver<AnalysisFormValues>,
    defaultValues: {
      food_name: '',
      food_category: 'Fruits',
      processing_condition: 'fresh',
      moisture_content_pct: 85,
      fat_content_pct: 0.5,
      ph_value: 4.5,
      water_activity: 0.98,
      microbial_risk: 'medium',
      oxygen_sensitivity: 'medium',
      light_sensitivity: 'low',
      moisture_sensitivity: 'high',
      oxidation_sensitivity: 'low',
      desired_shelf_life_days: 10,
      storage_temp_c: 4,
      relative_humidity_pct: 90,
      storage_type: 'chilled',
      exposure_to_sunlight: false,
      transport_duration_hours: 24,
      transport_type: 'road_refrigerated',
      mechanical_handling_intensity: 'medium',
      vibration_impact_exposure: 'medium',
      sustainability_preference: 'balanced',
      recyclability_requirement: false,
      biodegradable_preference: false,
      thermal_process_confirmed: false,
      thermal_process_type: '',
      thermal_process_authority: '',
      thermal_process_details: '',
      save_product: false,
    },
  })

  useEffect(() => {
    Promise.all([foodsApi.categories(), foodsApi.list()])
      .then(([cats, foods]) => {
        setCategories(cats)
        setCommodities(foods)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (presetPayload) {
      reset({ ...(presetPayload as Partial<AnalysisFormValues>) })
    }
  }, [presetPayload, reset])

  const selectedCategory = watch('food_category')
  const selectedProcessing = watch('processing_condition')
  const selectedStorage = watch('storage_type')
  const enteredPh = Number(watch('ph_value') ?? 6)
  const enteredAw = watch('water_activity')
  const isFreshProduce =
    selectedProcessing === 'fresh' && (selectedCategory === 'Fruits' || selectedCategory === 'Vegetables')
  const needsAmbientSafetyNotice =
    selectedStorage === 'ambient' &&
    enteredPh >= 4.6 &&
    selectedProcessing !== 'dried' &&
    (enteredAw === undefined || enteredAw === null || Number.isNaN(Number(enteredAw)) || Number(enteredAw) >= 0.85)

  const applyPresetCommodity = (idStr: string) => {
    const c = commodities.find((x) => x.id === Number(idStr))
    if (!c) return
    const p = c.properties
    reset({
      food_name: c.name,
      food_category: c.category_name,
      variety: c.variety || '',
      processing_condition: c.processing_condition,
      product_description: c.description,
      moisture_content_pct: p?.moisture_content_pct ?? 50,
      fat_content_pct: p?.fat_content_pct ?? 1,
      ph_value: p?.ph_value ?? 6.0,
      water_activity: p?.water_activity ?? undefined,
      microbial_risk: (p?.microbial_risk as 'low' | 'medium' | 'high') ?? 'medium',
      respiration_rate_ml_o2_kg_h: p?.respiration_rate_ml_o2_kg_h ?? undefined,
      respiration_rate_ml_co2_kg_h: p?.respiration_rate_ml_co2_kg_h ?? undefined,
      oxygen_sensitivity: (p?.oxygen_sensitivity as 'low' | 'medium' | 'high') ?? 'medium',
      light_sensitivity: (p?.light_sensitivity as 'low' | 'medium' | 'high') ?? 'medium',
      moisture_sensitivity: (p?.moisture_sensitivity as 'low' | 'medium' | 'high') ?? 'medium',
      oxidation_sensitivity: (p?.oxidation_sensitivity as 'low' | 'medium' | 'high') ?? 'medium',
      desired_shelf_life_days: c.typical_shelf_life_days,
      storage_temp_c: c.default_storage_temp_c,
      relative_humidity_pct: c.default_relative_humidity_pct,
      storage_type: c.default_storage_type,
      exposure_to_sunlight: false,
      transport_duration_hours: 24,
      transport_type: c.default_storage_type === 'ambient' ? 'road_ambient' : 'road_refrigerated',
      mechanical_handling_intensity: 'medium',
      vibration_impact_exposure: 'medium',
      sustainability_preference: 'balanced',
      recyclability_requirement: false,
      biodegradable_preference: false,
      product_mass_kg: c.processing_condition === 'fresh' ? 0.5 : undefined,
      package_surface_area_m2: c.processing_condition === 'fresh' ? 0.08 : undefined,
      headspace_volume_l: c.processing_condition === 'fresh' ? 0.7 : undefined,
      save_product: false,
    })
  }

  const onSubmit = async (values: AnalysisFormValues) => {
    setSubmitError('')
    setSubmitting(true)
    try {
      const payload: Record<string, unknown> = { ...(values as unknown as Record<string, unknown>) }
      if (!payload.thermal_process_type) delete payload.thermal_process_type
      const result = await recommendationsApi.analyze(payload)
      navigate(`/app/results/${result.id}`)
    } catch (err) {
      setSubmitError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Intelligent Food Packaging Analyzer</h1>
          <p className="text-sm text-slate-600 mt-1">
            Provide food characteristics, storage conditions, logistics exposure, and preferences for a hybrid recommendation.
          </p>
        </div>

        <div className="w-full md:w-72">
          <label className="block text-xs font-semibold uppercase tracking-wider text-[#0f766e] mb-1">
            <Sparkles className="inline h-3.5 w-3.5 mr-1" />
            Quick-Load Reference Commodity
          </label>
          <select
            defaultValue=""
            onChange={(e) => applyPresetCommodity(e.target.value)}
            className="w-full rounded-lg border border-emerald-300 bg-emerald-50/70 px-3 py-2 text-sm text-slate-900 focus:border-[#14532d] focus:outline-none"
          >
            <option value="">Select a seeded food example...</option>
            {commodities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.category_name} · {c.processing_condition})
              </option>
            ))}
          </select>
        </div>
      </div>

      {submitError && (
        <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 p-3.5 text-sm text-red-800">
          <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
          <span>{submitError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {/* Section A: Identification */}
        <section className="card-surface p-6">
          <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
            A. Food Identification
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="lg:col-span-2">
              <label className="text-xs font-semibold text-slate-700">Food Commodity Name *</label>
              <input {...register('food_name')} className={inputCls} placeholder="e.g., Strawberries, Roasted Almonds" />
              {errors.food_name && <p className="mt-1 text-xs text-red-600">{errors.food_name.message}</p>}
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Food Category *</label>
              <select {...register('food_category')} className={inputCls}>
                {categories.length > 0
                  ? categories.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)
                  : ['Fruits', 'Vegetables', 'Dairy Products', 'Meat and Poultry', 'Fish and Seafood', 'Bakery Products', 'Cereals and Grains', 'Nuts and Oilseeds', 'Processed Foods', 'Beverages'].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Processing Condition *</label>
              <select {...register('processing_condition')} className={inputCls}>
                <option value="fresh">Fresh</option>
                <option value="processed">Processed</option>
                <option value="dried">Dried</option>
                <option value="frozen">Frozen</option>
                <option value="ready-to-eat">Ready-to-eat</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Specific Variety</label>
              <input {...register('variety')} className={inputCls} placeholder="e.g., Alphonso, Whole salted" />
            </div>
            <div className="sm:col-span-1 lg:col-span-3">
              <label className="text-xs font-semibold text-slate-700">Product Description</label>
              <input {...register('product_description')} className={inputCls} placeholder="Optional notes on formulation, cut style, oil glaze, etc." />
            </div>
          </div>
        </section>

        {/* Section B: Properties */}
        <section className="card-surface p-6">
          <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
            B. Physical, Chemical & Biological Properties
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="text-xs font-semibold text-slate-700">Moisture Content (%) *</label>
              <input type="number" step="0.1" {...register('moisture_content_pct')} className={inputCls} />
              <p className="mt-1 text-[11px] text-slate-500">0–100% wet basis</p>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Oil / Fat Content (%) *</label>
              <input type="number" step="0.1" {...register('fat_content_pct')} className={inputCls} />
              <p className="mt-1 text-[11px] text-slate-500">&gt;10% triggers lipid oxidation checks</p>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">pH Value (0–14) *</label>
              <input type="number" step="0.1" {...register('ph_value')} className={inputCls} />
              <p className="mt-1 text-[11px] text-slate-500">≤4.2 acidic · 4.6–7 low-acid</p>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Water Activity (aw, 0–1)</label>
              <input type="number" step="0.01" {...register('water_activity')} className={inputCls} placeholder="Measured aw (e.g., 0.35 or 0.98)" />
              <p className="mt-1 text-[11px] text-slate-500">
                Measured aw preferred. If unknown, Packo applies a conservative policy (never estimates aw from moisture).
              </p>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Initial Microbial Risk</label>
              <select {...register('microbial_risk')} className={inputCls}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Oxygen Sensitivity</label>
              <select {...register('oxygen_sensitivity')} className={inputCls}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Light Sensitivity</label>
              <select {...register('light_sensitivity')} className={inputCls}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Moisture Sensitivity</label>
              <select {...register('moisture_sensitivity')} className={inputCls}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Oxidation Sensitivity</label>
              <select {...register('oxidation_sensitivity')} className={inputCls}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
          </div>

          {isFreshProduce && (
            <div className="mt-5 rounded-xl border border-teal-200 bg-teal-50/60 p-4">
              <div className="flex items-center gap-2 text-sm font-bold text-[#0f766e]">
                <Info className="h-4 w-4" />
                Fresh Produce Respiration & MAP Geometry (Conditional)
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Used to size breathable / micro-perforated films and check anaerobic respiration risk.
              </p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div>
                  <label className="text-xs font-semibold text-slate-700">O₂ Resp. Rate (mL/kg·h)</label>
                  <input type="number" step="0.1" {...register('respiration_rate_ml_o2_kg_h')} className={inputCls} placeholder="e.g., 22" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">CO₂ Resp. Rate (mL/kg·h)</label>
                  <input type="number" step="0.1" {...register('respiration_rate_ml_co2_kg_h')} className={inputCls} placeholder="e.g., 24" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">Product Mass (kg)</label>
                  <input type="number" step="0.05" {...register('product_mass_kg')} className={inputCls} placeholder="0.5" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">Headspace Volume (L)</label>
                  <input type="number" step="0.1" {...register('headspace_volume_l')} className={inputCls} placeholder="0.7" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-700">Surface Area (m²)</label>
                  <input type="number" step="0.01" {...register('package_surface_area_m2')} className={inputCls} placeholder="0.08" />
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Section C & D */}
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="card-surface p-6">
            <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
              C. Storage Requirements
            </h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="text-xs font-semibold text-slate-700">Desired Shelf Life (days) *</label>
                <input type="number" {...register('desired_shelf_life_days')} className={inputCls} />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Storage Type *</label>
                <select {...register('storage_type')} className={inputCls}>
                  <option value="ambient">Ambient</option>
                  <option value="chilled">Chilled</option>
                  <option value="frozen">Frozen</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Storage Temperature (°C) *</label>
                <input type="number" step="0.5" {...register('storage_temp_c')} className={inputCls} />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Relative Humidity (%) *</label>
                <input type="number" step="1" {...register('relative_humidity_pct')} className={inputCls} />
              </div>
              <label className="sm:col-span-2 flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
                <input type="checkbox" {...register('exposure_to_sunlight')} className="h-4 w-4 accent-[#14532d]" />
                Exposed to retail lighting / direct sunlight
              </label>
            </div>
          </section>

          <section className="card-surface p-6">
            <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
              D. Transportation Conditions
            </h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="text-xs font-semibold text-slate-700">Transport Duration (hours)</label>
                <input type="number" step="1" {...register('transport_duration_hours')} className={inputCls} />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Transport Type</label>
                <select {...register('transport_type')} className={inputCls}>
                  <option value="road_ambient">Road (Ambient)</option>
                  <option value="road_refrigerated">Road (Refrigerated / Reefer)</option>
                  <option value="sea_container">Sea Freight</option>
                  <option value="air_cargo">Air Cargo</option>
                  <option value="local_farm_market">Local Farm-to-Market</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Mechanical Handling Intensity</label>
                <select {...register('mechanical_handling_intensity')} className={inputCls}>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High (rough/bulk stacking)</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700">Vibration & Impact Exposure</label>
                <select {...register('vibration_impact_exposure')} className={inputCls}>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </div>
            </div>
          </section>
        </div>

        {/* Section E: Preferences */}
        <section className="card-surface p-6">
          <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
            E. Packaging Preferences, Budget & Sustainability
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="text-xs font-semibold text-slate-700">Preferred Packaging Format</label>
              <select {...register('preferred_packaging_type')} className={inputCls}>
                <option value="">No preference</option>
                <option value="pouch">Flexible Pouch</option>
                <option value="wrap">Flow-Wrap / Film</option>
                <option value="tray">Rigid Tray / Clamshell</option>
                <option value="bottle">Bottle</option>
                <option value="jar">Glass Jar</option>
                <option value="can">Metal Can</option>
                <option value="bag">Bag / Sack</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Max Unit Cost (USD / pack)</label>
              <input type="number" step="0.01" {...register('max_packaging_cost_usd')} className={inputCls} placeholder="e.g., 0.12" />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Optimization Priority</label>
              <select {...register('sustainability_preference')} className={inputCls}>
                <option value="balanced">Balanced (Barrier + Eco + Cost)</option>
                <option value="high">Sustainability Priority</option>
                <option value="performance_first">Maximum Barrier Performance</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Override Unit Weight (g)</label>
              <input type="number" step="1" {...register('packaging_weight_g')} className={inputCls} placeholder="Uses default if blank" />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-6">
            <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input type="checkbox" {...register('recyclability_requirement')} className="h-4 w-4 accent-[#14532d]" />
              Prioritize recyclable materials
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input type="checkbox" {...register('biodegradable_preference')} className="h-4 w-4 accent-[#14532d]" />
              Consider biodegradable / bio-based options
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input type="checkbox" {...register('save_product')} className="h-4 w-4 accent-[#14532d]" />
              Save product profile for future reuse
            </label>
          </div>
        </section>

        {/* Conditional Ambient Low-Acid High-aw Safety Declaration Panel */}
        {needsAmbientSafetyNotice && (
          <section className="rounded-xl border border-red-300 bg-red-50/70 p-5 space-y-3">
            <div className="flex items-start gap-2.5 text-sm font-bold text-red-900">
              <AlertCircle className="h-5 w-5 shrink-0 mt-0.5 text-red-700" />
              <span>
                Food-Safety Gate: Low-Acid Ambient Food (pH ≥ 4.6,{' '}
                {enteredAw === undefined || enteredAw === null || Number.isNaN(Number(enteredAw))
                  ? 'aw UNKNOWN — conservative policy'
                  : `aw ${enteredAw}`}
                )
              </span>
            </div>
            {selectedProcessing !== 'processed' ? (
              <p className="text-xs text-red-900">
                Ambient storage of a <strong>{selectedProcessing}</strong> low-acid, high-water-activity (or unverified aw) food poses severe <em>C. botulinum</em> / pathogen risk. Submitting will record a <strong>SAFETY BLOCK</strong> with no packaging ranking or shelf-life estimate. Switch to Chilled/Frozen or supply a measured aw &lt; 0.85.
              </p>
            ) : (
              <div className="space-y-3">
                <p className="text-xs text-red-900">
                  A checkbox below is a <strong>user declaration only — NOT proof of validated thermal processing</strong>. Even when supplied, any recommendations remain strictly <strong>CONDITIONAL</strong> pending independent process-authority validation.
                </p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="text-xs font-semibold text-red-950">Thermal Process Type *</label>
                    <select {...register('thermal_process_type')} className={inputCls}>
                      <option value="">Select process type...</option>
                      <option value="retort">Retort sterilization (commercial sterility)</option>
                      <option value="aseptic">Aseptic processing & filling</option>
                      <option value="uht">UHT sterilization</option>
                      <option value="other_validated">Other process-authority validated method</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-red-950">Process Authority / Study Ref (optional)</label>
                    <input {...register('thermal_process_authority')} className={inputCls} placeholder="e.g., PA-2026-04 / Lab ID" />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="text-xs font-semibold text-red-950">Process Details (time/temp, F₀, sterility protocol) *</label>
                    <input {...register('thermal_process_details')} className={inputCls} placeholder="e.g., Retort 121°C / 25 min, target F0 ≥ 6, incubation protocol" />
                  </div>
                </div>
                <label className="flex items-start gap-2 text-xs text-red-950 font-medium cursor-pointer">
                  <input type="checkbox" {...register('thermal_process_confirmed')} className="mt-0.5 h-4 w-4 accent-red-700" />
                  <span>I declare that this product undergoes a scheduled retort or aseptic process (I understand this declaration does NOT verify safety or replace independent validation).</span>
                </label>
              </div>
            )}
          </section>
        )}

        <div className="flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate('/app/dashboard')}
            className="rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-lg bg-[#14532d] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#166534] disabled:opacity-60 transition cursor-pointer shadow-sm"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FlaskConical className="h-4 w-4" />}
            {submitting ? 'Running Hybrid Engine...' : 'Generate Packaging Recommendations'}
          </button>
        </div>
      </form>
    </div>
  )
}

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  BarChart2,
  Clock,
  RefreshCw,
  ShieldCheck,
  Star,
  TrendingUp,
} from 'lucide-react';
import {
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  aegisApi,
  type AegisRootInfo,
  type SocOverviewResponse,
  type TrackingExperimentsResponse,
} from '@/api/aegis';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import toast from 'react-hot-toast';

function WaveOverlay({ variant = 'teal' }: { variant?: 'teal' | 'sand' }) {
  const c1 = variant === 'sand' ? 'rgba(255,244,228,0.20)' : 'rgba(56, 204, 224, 0.16)';
  const c2 = variant === 'sand' ? 'rgba(255,235,205,0.12)' : 'rgba(22, 130, 148, 0.20)';
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 300 70"
      preserveAspectRatio="none"
      className="pointer-events-none absolute inset-x-0 bottom-0 h-14 w-full opacity-90"
    >
      <path d="M0,44 C65,18 140,60 215,34 C255,20 280,32 300,26 L300,70 L0,70 Z" fill={c2} />
      <path d="M0,56 C85,32 165,64 245,42 C270,35 288,44 300,40 L300,70 L0,70 Z" fill={c1} />
    </svg>
  );
}

export default function SocOverviewPage() {
  const [overview, setOverview] = useState<SocOverviewResponse | null>(null);
  const [rootInfo, setRootInfo] = useState<AegisRootInfo | null>(null);
  const [tracking, setTracking] = useState<TrackingExperimentsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [ov, rt, tr] = await Promise.all([
        aegisApi.getSocOverview(),
        aegisApi.getRoot(),
        aegisApi.getTrackingExperiments(),
      ]);
      setOverview(ov);
      setRootInfo(rt);
      setTracking(tr);
    } catch {
      // handled by interceptor
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleActivate = async (modelId: string) => {
    try {
      await aegisApi.activateModel(modelId);
      toast.success(`Activated model ${modelId}`);
      loadData();
    } catch {
      // handled
    }
  };

  if (loading && !overview) {
    return (
      <div className="p-6">
        <LoadingSkeleton lines={8} />
      </div>
    );
  }

  const totalTraffic = overview?.total_analyzed_traffic ?? 0;
  const normalCount = overview?.normal_traffic_count ?? 0;
  const attackCount = overview?.detected_attacks ?? 0;
  const criticalHigh = overview?.critical_high_events ?? 0;
  const totalReports = overview?.total_saved_reports ?? 0;
  const active = overview?.active_model;

  const normalPct = totalTraffic > 0 ? Math.round((normalCount / totalTraffic) * 100) : 0;
  const attackPct = totalTraffic > 0 ? Math.round((attackCount / totalTraffic) * 100) : 0;
  const critPct = totalTraffic > 0 ? Math.round((criticalHigh / totalTraffic) * 100) : 0;

  // 4-Stage Threat Funnel (mirrors reference funnel with real SOC telemetry)
  const funnelBase = Math.max(totalTraffic, 1);
  const funnelStages = [
    {
      label: 'Analyzed Flows',
      count: totalTraffic,
      pct: totalTraffic > 0 ? 100 : 0,
      widthClass: 'w-full',
      gradient: 'from-[#166073] to-[#114857]',
      dotColor: '#2ec4d6',
    },
    {
      label: 'Flagged Attacks',
      count: attackCount,
      pct: totalTraffic > 0 ? Math.round((attackCount / funnelBase) * 100) : 0,
      widthClass: 'w-[84%]',
      gradient: 'from-[#3a6c79] to-[#2b525e]',
      dotColor: '#6999a6',
    },
    {
      label: 'High / Critical',
      count: criticalHigh,
      pct: totalTraffic > 0 ? Math.round((criticalHigh / funnelBase) * 100) : 0,
      widthClass: 'w-[68%]',
      gradient: 'from-[#b59d84] to-[#967f66]',
      dotColor: '#d4b28c',
    },
    {
      label: 'Intel Reports',
      count: totalReports,
      pct: totalTraffic > 0 ? Math.min(100, Math.round((totalReports / funnelBase) * 100)) : 0,
      widthClass: 'w-[54%]',
      gradient: 'from-[#c77d49] to-[#9e5d31]',
      dotColor: '#d48c54',
    },
  ];

  // Security Activity Donut Data
  const lowMedCount = Math.max(0, attackCount - criticalHigh);
  const donutRaw = [
    { name: 'Normal', value: normalCount, pct: normalPct, color: '#2ec4d6' },
    { name: 'Low / Med', value: lowMedCount, pct: totalTraffic > 0 ? Math.round((lowMedCount / totalTraffic) * 100) : 0, color: '#e5d4be' },
    { name: 'Critical / High', value: criticalHigh, pct: critPct, color: '#d48c54' },
  ];
  const hasTraffic = totalTraffic > 0;
  const donutChartData = hasTraffic
    ? donutRaw.filter((d) => d.value > 0)
    : [{ name: 'Awaiting Traffic', value: 1, pct: 100, color: '#134454' }];

  // Performance Trend Line Data (from real experiment runs)
  const expSource =
    (tracking?.json_experiments?.length ?? 0) > 0
      ? tracking!.json_experiments
      : tracking?.postgres_experiments ?? [];

  const trendData = [...expSource]
    .slice(0, 6)
    .reverse()
    .map((r, idx) => ({
      label: `Run ${idx + 1}`,
      accuracy: Number(((Number(r.accuracy ?? 0)) * 100).toFixed(1)),
      f1: Number(((Number(r.f1_score ?? 0)) * 100).toFixed(1)),
    }));

  // Top Ranked Items (Attack Categories if analyzed, else Registered Models by F1)
  const atkEntries = Object.entries(overview?.attack_distribution ?? {}).sort((a, b) => b[1] - a[1]);
  const topList =
    atkEntries.length > 0
      ? atkEntries.slice(0, 3).map(([name, val], idx) => ({
          rank: idx + 1,
          name,
          displayVal: `${val.toLocaleString()} flows`,
          pct: Math.max(15, Math.round((val / Math.max(atkEntries[0][1], 1)) * 100)),
          barGradient:
            idx === 0
              ? 'from-[#2ec4d6] to-[#63dbe6]'
              : idx === 1
                ? 'from-[#93b0b8] to-[#ded2c0]'
                : 'from-[#a6805c] to-[#d9a673]',
        }))
      : (overview?.models_summary ?? []).slice(0, 3).map((m, idx) => {
          const score = Math.round(((m.f1_score ?? m.accuracy ?? 0) * 100));
          return {
            rank: idx + 1,
            name: m.model_id,
            displayVal: `${score}% F1`,
            pct: Math.max(15, score),
            barGradient:
              idx === 0
                ? 'from-[#2ec4d6] to-[#63dbe6]'
                : idx === 1
                  ? 'from-[#93b0b8] to-[#ded2c0]'
                  : 'from-[#a6805c] to-[#d9a673]',
          };
        });

  return (
    <div className="space-y-5 w-full animate-fade-in">
      {/* Subtle Top Action Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="aegis-pill rounded-full px-3 py-1 text-[#b8dbe6]">
            Active Detector:{' '}
            <strong className="text-white font-mono">{active?.model_id ?? 'None selected'}</strong>
          </span>
          <span className="aegis-pill rounded-full px-3 py-1 text-[#b8dbe6]">
            Groq LLaMA 3.1:{' '}
            <strong className={rootInfo?.groq_configured ? 'text-emerald-300' : 'text-[#e6be94]'}>
              {rootInfo?.groq_configured ? 'Connected' : 'Evidence Fallback'}
            </strong>
          </span>
          <span className="aegis-pill rounded-full px-3 py-1 text-[#b8dbe6]">
            Database:{' '}
            <strong
              className={
                rootInfo?.database_connected ? 'text-emerald-300' : 'text-red-400'
              }
            >
              {`PostgreSQL (${rootInfo?.database_connected ? 'Connected' : 'Offline'})`}
            </strong>
          </span>
        </div>

        <div className="flex items-center gap-2">
          {active && !active.is_active && (
            <button
              onClick={() => handleActivate(active.model_id)}
              className="aegis-pill rounded-full px-3 py-1 text-cyan-300 hover:text-white"
            >
              Activate Model
            </button>
          )}
          <button
            onClick={loadData}
            className="aegis-pill rounded-full px-3.5 py-1 text-[#d1eaf2] hover:text-white inline-flex items-center gap-1.5 transition-colors"
          >
            <RefreshCw size={12} /> Refresh
          </button>
        </div>
      </div>

      {/* ── Row 1: 4 Wave-Silk KPI Cards ─────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {/* Card 1 */}
        <div className="relative overflow-hidden rounded-2xl p-4 aegis-kpi-deep-teal shadow-lg">
          <WaveOverlay variant="teal" />
          <div className="relative z-10">
            <div className="w-9 h-9 rounded-xl bg-white/10 border border-cyan-300/20 flex items-center justify-center mb-3">
              <BarChart2 size={17} className="text-[#4dd8e6]" />
            </div>
            <p className="text-xs text-[#b5d6e0]">Analyzed Traffic</p>
            <p className="text-[28px] font-bold text-white tracking-tight mt-0.5">
              {totalTraffic.toLocaleString()}
            </p>
            <p className="text-xs text-[#4ee3b5] mt-1 inline-flex items-center gap-1">
              <ArrowUpRight size={13} /> {totalReports} reports saved
            </p>
          </div>
        </div>

        {/* Card 2 */}
        <div className="relative overflow-hidden rounded-2xl p-4 aegis-kpi-ocean shadow-lg">
          <WaveOverlay variant="teal" />
          <div className="relative z-10">
            <div className="w-9 h-9 rounded-xl bg-white/10 border border-cyan-300/20 flex items-center justify-center mb-3">
              <ShieldCheck size={17} className="text-[#5eead4]" />
            </div>
            <p className="text-xs text-[#b5d6e0]">Normal Traffic</p>
            <p className="text-[28px] font-bold text-white tracking-tight mt-0.5">
              {normalCount.toLocaleString()}
            </p>
            <p className="text-xs text-[#4ee3b5] mt-1 inline-flex items-center gap-1">
              <ArrowUpRight size={13} /> {normalPct}% benign share
            </p>
          </div>
        </div>

        {/* Card 3 */}
        <div className="relative overflow-hidden rounded-2xl p-4 aegis-kpi-teal-sand shadow-lg">
          <WaveOverlay variant="sand" />
          <div className="relative z-10">
            <div className="w-9 h-9 rounded-xl bg-black/20 border border-[#e2b686]/35 flex items-center justify-center mb-3">
              <Star size={17} className="text-[#f0c78a]" />
            </div>
            <p className="text-xs text-[#e5ded4]">Detected Attacks</p>
            <p className="text-[28px] font-bold text-white tracking-tight mt-0.5">
              {attackCount.toLocaleString()}
            </p>
            <p className="text-xs text-[#8ef0c7] mt-1 inline-flex items-center gap-1">
              <ArrowUpRight size={13} /> {attackPct}% attack rate
            </p>
          </div>
        </div>

        {/* Card 4 */}
        <div className="relative overflow-hidden rounded-2xl p-4 aegis-kpi-warm-sand shadow-lg">
          <WaveOverlay variant="sand" />
          <div className="relative z-10">
            <div className="w-9 h-9 rounded-xl bg-black/20 border border-white/25 flex items-center justify-center mb-3">
              <AlertTriangle size={17} className="text-[#ffe3b8]" />
            </div>
            <p className="text-xs text-[#f3e7d8]">Critical / High Events</p>
            <p className="text-[28px] font-bold text-white tracking-tight mt-0.5">
              {criticalHigh.toLocaleString()}
            </p>
            <p className="text-xs text-[#ffe3b8] mt-1 inline-flex items-center gap-1">
              <ArrowDownRight size={13} />{' '}
              {active?.accuracy != null ? `${(active.accuracy * 100).toFixed(1)}% model acc` : `${overview?.total_models ?? 0} models`}
            </p>
          </div>
        </div>
      </div>

      {/* ── Row 2: Threat Funnel + Security Activity Donut ──────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left: Threat Pipeline Funnel */}
        <div className="lg:col-span-7 aegis-glass rounded-2xl p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2.5">
              <BarChart2 size={17} className="text-[#4dd8e6]" />
              <h2 className="text-[15px] font-semibold text-white">Threat Pipeline</h2>
            </div>
            <Link
              to="/batch"
              className="text-xs text-[#9ac2cf] hover:text-white inline-flex items-center gap-1 transition-colors"
            >
              View Details <ArrowRight size={13} />
            </Link>
          </div>

          <div className="flex items-center gap-6 py-1">
            {/* Tapered Funnel Bars */}
            <div className="flex-1 flex flex-col items-center gap-2">
              {funnelStages.map((stage) => (
                <div
                  key={stage.label}
                  className={`${stage.widthClass} rounded-xl bg-gradient-to-r ${stage.gradient} py-2.5 px-4 text-center border border-white/10 shadow-md transition-all`}
                >
                  <p className="text-xs text-white/85 font-medium">{stage.label}</p>
                  <p className="text-base font-bold text-white leading-tight">
                    {stage.count.toLocaleString()}
                  </p>
                </div>
              ))}
            </div>

            {/* Vertical Milestone Dot Track */}
            <div className="relative flex flex-col justify-between h-[212px] pr-2">
              <div className="absolute left-[5px] top-3 bottom-3 w-px bg-gradient-to-b from-[#2ec4d6] via-[#d4b28c] to-[#d48c54] opacity-50" />
              {funnelStages.map((stage) => (
                <div key={stage.label} className="relative flex items-center gap-3">
                  <span
                    className="w-3 h-3 rounded-full ring-2 ring-[#071a23] z-10 shrink-0"
                    style={{ backgroundColor: stage.dotColor }}
                  />
                  <span className="text-xs font-mono text-[#d7ecf2] w-10 text-right">
                    {stage.pct}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right: Security Activity Donut */}
        <div className="lg:col-span-5 aegis-glass rounded-2xl p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2.5">
              <Clock size={17} className="text-[#9ac2cf]" />
              <h2 className="text-[15px] font-semibold text-white">Security Activity</h2>
            </div>
            <Link
              to="/reports"
              className="text-xs text-[#9ac2cf] hover:text-white inline-flex items-center gap-1 transition-colors"
            >
              View Report <ArrowRight size={13} />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 items-center gap-2">
            <div className="relative h-48">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={donutChartData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={56}
                    outerRadius={78}
                    stroke="none"
                    paddingAngle={hasTraffic ? 2 : 0}
                  >
                    {donutChartData.map((d, i) => (
                      <Cell key={i} fill={d.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#071c26',
                      borderColor: '#1f5366',
                      borderRadius: '10px',
                      color: '#e6f1f5',
                      fontSize: '12px',
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-2xl font-bold text-white">{totalTraffic.toLocaleString()}</span>
                <span className="text-[11px] text-[#8ab0bd]">Events</span>
              </div>
            </div>

            <div className="space-y-2.5 px-2">
              {donutRaw.map((item) => (
                <div key={item.name} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2 text-[#cbe3eb]">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: item.color }} />
                    <span>{item.name}</span>
                  </div>
                  <span className="font-mono text-white font-semibold">{item.pct}%</span>
                </div>
              ))}
              <div className="pt-2 border-t border-teal-400/15 text-xs text-[#4ee3b5] flex items-center gap-1">
                <ArrowUpRight size={13} /> {overview?.total_models ?? 0} detectors registered
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ── Row 3: Model Performance Trend + Top Threats / Models ────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left: Performance Trend Line */}
        <div className="lg:col-span-6 aegis-glass rounded-2xl p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2.5">
              <TrendingUp size={17} className="text-[#4dd8e6]" />
              <h2 className="text-[15px] font-semibold text-white">Model Performance Trend</h2>
            </div>
            <div className="flex items-center gap-4 text-xs text-[#a5c5d1]">
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-[#2ec4d6]" /> Accuracy
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-[#e0b589]" /> F1-Score
              </span>
            </div>
          </div>

          {trendData.length === 0 ? (
            <div className="h-52 flex flex-col items-center justify-center text-xs text-[#7fa4b2]">
              <Activity size={24} className="mb-2 opacity-50" />
              <p>Train XGBoost or Random Forest models to plot accuracy and F1 progression.</p>
            </div>
          ) : (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(94, 189, 206, 0.12)" vertical={false} />
                  <XAxis dataKey="label" stroke="#7ea4b2" fontSize={11} tickLine={false} />
                  <YAxis domain={[0, 100]} stroke="#7ea4b2" fontSize={11} tickLine={false} unit="%" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#071c26',
                      borderColor: '#1f5366',
                      borderRadius: '10px',
                      color: '#e6f1f5',
                      fontSize: '12px',
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="accuracy"
                    name="Accuracy (%)"
                    stroke="#2ec4d6"
                    strokeWidth={2.5}
                    dot={{ r: 4, fill: '#2ec4d6', strokeWidth: 0 }}
                    activeDot={{ r: 6 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="f1"
                    name="F1-Score (%)"
                    stroke="#e0b589"
                    strokeWidth={2.5}
                    dot={{ r: 4, fill: '#e0b589', strokeWidth: 0 }}
                    activeDot={{ r: 6 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Right: Top Threats / Detectors */}
        <div className="lg:col-span-6 aegis-glass rounded-2xl p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2.5">
              <Star size={17} className="text-[#f0c78a]" />
              <h2 className="text-[15px] font-semibold text-white">
                {atkEntries.length > 0 ? 'Top Threat Categories' : 'Top Trained Detectors'}
              </h2>
            </div>
            <Link
              to="/evaluation"
              className="text-xs text-[#9ac2cf] hover:text-white inline-flex items-center gap-1 transition-colors"
            >
              View All <ArrowRight size={13} />
            </Link>
          </div>

          {topList.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-xs text-[#7fa4b2]">
              No threats or models recorded yet.
            </div>
          ) : (
            <div className="space-y-4 my-auto">
              {topList.map((item) => (
                <div key={item.name} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="text-[#8cb2bf] font-mono w-4">{item.rank}</span>
                      <span className="text-white font-medium truncate">{item.name}</span>
                    </div>
                    <span className="text-[#d7ecf2] font-mono shrink-0 ml-2">{item.displayVal}</span>
                  </div>
                  <div className="ml-7 h-2 rounded-full bg-[#061821] border border-teal-400/10 overflow-hidden">
                    <div
                      className={`h-full rounded-full bg-gradient-to-r ${item.barGradient}`}
                      style={{ width: `${item.pct}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* ── Bottom Frosted Motto Pill (from reference UI) ───────────────────── */}
      <div className="flex items-center justify-center gap-4 pt-2">
        <div className="hidden sm:block h-px flex-1 max-w-[140px] bg-gradient-to-r from-transparent to-teal-400/35" />
        <div className="aegis-pill rounded-full px-6 py-2 flex items-center gap-2.5 text-xs sm:text-sm text-[#d9eff5] shadow-lg">
          <TrendingUp size={15} className="text-[#4dd8e6]" />
          <span className="font-serif italic tracking-wide">Detect Earlier. Explain Deeper.</span>
        </div>
        <div className="hidden sm:block h-px flex-1 max-w-[140px] bg-gradient-to-l from-transparent to-teal-400/35" />
      </div>
    </div>
  );
}

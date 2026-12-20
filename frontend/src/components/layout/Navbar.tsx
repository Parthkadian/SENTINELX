import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Activity, Bell, Calendar, Search, User, Wifi, WifiOff } from 'lucide-react';
import { clsx } from 'clsx';
import { healthApi } from '@/api';
import { useAppStore } from '@/store/appStore';

const ROUTE_TITLES: Record<string, string> = {
  '/': 'Threat Tracker',
  '/detection': 'Threat Detection',
  '/intelligence': 'Threat Intelligence',
  '/batch': 'Batch Analysis',
  '/analytics': 'Analytics Hub',
  '/evaluation': 'Model Management',
  '/experiments': 'Experiment Tracking',
  '/reports': 'Security Reports',
  '/dataset': 'Dataset Studio',
  '/training': 'Model Training',
  '/explainability': 'XAI Explorer',
  '/lab': 'Intelligence Lab',
  '/validation': 'Model Validation',
  '/prediction': 'Prediction Playground',
  '/metrics': 'Model Metrics',
};

const QUICK_ROUTES = [
  { label: 'SOC Overview — Threat Tracker', path: '/' },
  { label: 'Threat Detection — Single Flow & SHAP', path: '/detection' },
  { label: 'Threat Intelligence — Groq LLaMA 3.1 Report', path: '/intelligence' },
  { label: 'Batch Analysis — CSV Scan & Export', path: '/batch' },
  { label: 'Analytics Hub — Correlation & IQR Outliers', path: '/analytics' },
  { label: 'Model Management — Activate & Compare', path: '/evaluation' },
  { label: 'Experiment Tracking — MLflow & JSON Runs', path: '/experiments' },
  { label: 'Reports — JSON, CSV & PDF Exports', path: '/reports' },
  { label: 'Datasets — Upload & Profile UNSW-NB15', path: '/dataset' },
  { label: 'Train Model — XGBoost & Random Forest', path: '/training' },
];

export function Navbar() {
  const { health, setHealth, models } = useAppStore();
  const [checking, setChecking] = useState(false);
  const [search, setSearch] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;
    const check = async () => {
      setChecking(true);
      try {
        const h = await healthApi.check();
        if (!cancelled) setHealth(h);
      } catch {
        if (!cancelled) setHealth(null);
      } finally {
        if (!cancelled) setChecking(false);
      }
    };
    check();
    const interval = setInterval(check, 30_000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [setHealth]);

  const isOk = health?.status === 'ok';
  const pageTitle = ROUTE_TITLES[location.pathname] ?? 'SENTINELX Security';

  const matches = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return [];
    const routeHits = QUICK_ROUTES.filter((r) => r.label.toLowerCase().includes(q)).map((r) => ({
      title: r.label,
      subtitle: r.path,
      path: r.path,
    }));
    const modelHits = models
      .filter((m) => m.model_id.toLowerCase().includes(q) || m.model_type.toLowerCase().includes(q))
      .slice(0, 4)
      .map((m) => ({
        title: `Model: ${m.model_id}`,
        subtitle: `${m.model_type} · F1: ${m.f1_score ?? '—'}`,
        path: '/evaluation',
      }));
    return [...routeHits, ...modelHits].slice(0, 6);
  }, [search, models]);

  return (
    <header className="relative z-20 px-6 pt-5 pb-3 flex flex-col gap-3.5 shrink-0">
      {/* Top row: Serif Display Title + Pill Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-serif text-3xl sm:text-[34px] font-medium tracking-tight text-white drop-shadow-sm">
          {pageTitle}
        </h1>

        <div className="flex items-center gap-2.5">
          {/* Status / Telemetry Window Pill */}
          <div className="aegis-pill rounded-full px-3.5 py-1.5 flex items-center gap-2 text-xs text-[#d6ecf2]">
            <Calendar size={13} className="text-[#4dd8e6]" />
            <span>
              {checking ? (
                <span className="inline-flex items-center gap-1.5 text-amber-300">
                  <Activity size={12} className="animate-pulse" /> Syncing
                </span>
              ) : isOk ? (
                <span className="inline-flex items-center gap-1.5">
                  <Wifi size={12} className="text-emerald-400" />
                  <span>Live Telemetry · {models.length} Models</span>
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 text-red-400">
                  <WifiOff size={12} /> API Offline
                </span>
              )}
            </span>
          </div>

          {health?.active_training && (
            <div className="aegis-pill rounded-full px-3 py-1.5 flex items-center gap-1.5 text-xs text-cyan-300">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-cyan-400" />
              </span>
              Training
            </div>
          )}

          {/* Bell Icon */}
          <button
            onClick={() => navigate('/reports')}
            title="View Saved Security Reports"
            className={clsx(
              'relative w-9 h-9 rounded-full aegis-pill flex items-center justify-center text-[#c7e2ec] hover:text-white transition-colors',
            )}
          >
            <Bell size={15} />
            <span className="absolute top-1.5 right-2 w-2 h-2 rounded-full bg-[#2ec4d6] ring-2 ring-[#071a23]" />
          </button>

          {/* User / SOC Analyst Profile */}
          <button
            onClick={() => navigate('/')}
            title="SENTINELX SOC Analyst"
            className="w-9 h-9 rounded-full aegis-pill flex items-center justify-center text-[#c7e2ec] hover:text-white transition-colors"
          >
            <User size={15} />
          </button>
        </div>
      </div>

      {/* Centered Frosted Search Bar Pill */}
      <div className="relative max-w-xl w-full mx-auto">
        <div className="aegis-pill rounded-full px-4 py-2 flex items-center gap-2.5 focus-within:border-cyan-400/50 transition-colors">
          <Search size={15} className="text-[#7ca4b3] shrink-0" />
          <input
            type="text"
            value={search}
            onFocus={() => setSearchFocused(true)}
            onBlur={() => setTimeout(() => setSearchFocused(false), 180)}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search threats, models, analytics, or reports..."
            className="w-full bg-transparent text-xs sm:text-sm text-white placeholder-[#7ca4b3] focus:outline-none"
          />
        </div>

        {searchFocused && matches.length > 0 && (
          <div className="absolute left-0 right-0 mt-1.5 rounded-2xl aegis-glass p-2 z-50 space-y-1">
            {matches.map((m, idx) => (
              <button
                key={idx}
                onMouseDown={() => {
                  navigate(m.path);
                  setSearch('');
                }}
                className="w-full text-left px-3 py-2 rounded-xl hover:bg-[#16495c]/60 transition-colors flex items-center justify-between text-xs"
              >
                <span className="text-white font-medium">{m.title}</span>
                <span className="text-[#7ca4b3] font-mono text-[11px]">{m.subtitle}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </header>
  );
}

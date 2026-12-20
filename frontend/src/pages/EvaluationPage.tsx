import { useEffect, useState } from 'react';
import {
  RefreshCw,
  ChevronRight,
  Calendar,
  Database,
  Target,
  Layers,
  CheckCircle2,
  Trash2,
  Cpu,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useModels } from '@/hooks/useModels';
import { PageGuide } from '@/components/common/PageGuide';
import { useAppStore } from '@/store/appStore';
import { MetricsCards } from '@/components/evaluation/MetricsCards';
import { ConfusionMatrix } from '@/components/evaluation/ConfusionMatrix';
import { ROCCurve } from '@/components/evaluation/ROCCurve';
import { FeatureImportance } from '@/components/evaluation/FeatureImportance';
import { EmptyState } from '@/components/common/EmptyState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';
import { StatusBadge } from '@/components/common/StatusBadge';
import { ErrorPanel } from '@/components/common/ErrorPanel';
import { ExportButton } from '@/components/common/ExportButton';
import { HowItWorks } from '@/components/common/HowItWorks';
import { isAppError } from '@/api/client';
import { aegisApi } from '@/api/aegis';
import { modelsApi } from '@/api';
import toast from 'react-hot-toast';
import type { ModelMeta, ModelMetrics } from '@/types';

type EvalTab = 'metrics' | 'charts' | 'importance' | 'compare';

function fmtTrainedAt(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const yestStart = new Date(todayStart.getTime() - 86_400_000);
  const time = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  if (d >= todayStart) return `Today ${time}`;
  if (d >= yestStart) return `Yesterday ${time}`;
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' }) + ` ${time}`;
}

const ACCENT = [
  'border-l-[#2ec4d6]',
  'border-l-[#d4b28c]',
  'border-l-emerald-400',
  'border-l-[#d48c54]',
  'border-l-sky-400',
];

function ModelCard({
  model,
  selected,
  isActive,
  index,
  onClick,
}: {
  model: ModelMeta & { is_active?: boolean; precision?: number; recall?: number; roc_auc?: number; false_positive_rate?: number };
  selected: boolean;
  isActive: boolean;
  index: number;
  onClick: () => void;
}) {
  const accent = ACCENT[index % ACCENT.length];
  const shortId = model.model_id.slice(-8).toUpperCase();
  const displayType = model.model_type
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <button
      onClick={onClick}
      className={`text-left aegis-glass border-l-4 rounded-2xl px-4 py-3.5 transition-all group w-full ${accent} ${
        selected ? 'ring-1 ring-[#2ec4d6]/70 bg-[#113d4d]/60' : 'hover:bg-[#103645]/50'
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-white font-semibold text-sm truncate">{displayType}</p>
        <div className="flex items-center gap-1.5 shrink-0">
          {isActive && (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
              Active
            </span>
          )}
          <ChevronRight
            size={14}
            className="text-[#7ca4b3] group-hover:text-white transition-colors"
          />
        </div>
      </div>

      <p className="text-[#7ca4b3] text-[10px] font-mono mt-0.5 truncate" title={model.model_id}>
        #{shortId} · {model.model_id}
      </p>

      <div className="mt-2.5 grid grid-cols-2 gap-x-2 gap-y-1 text-[11px]">
        {model.created_at && (
          <div className="flex items-center gap-1 col-span-2 text-[#9dc0cc]">
            <Calendar size={10} className="shrink-0" />
            <span>{fmtTrainedAt(model.created_at)}</span>
          </div>
        )}
        {model.dataset_filename && (
          <div className="flex items-center gap-1 text-[#8cb2bf] truncate">
            <Database size={10} className="shrink-0" />
            <span className="truncate">{model.dataset_filename}</span>
          </div>
        )}
        {model.feature_names?.length > 0 && (
          <div className="flex items-center gap-1 text-[#8cb2bf]">
            <Layers size={10} className="shrink-0" />
            <span>{model.feature_names.length} features</span>
          </div>
        )}
        {model.target_column && (
          <div className="flex items-center gap-1 text-[#8cb2bf] col-span-2">
            <Target size={10} className="shrink-0" />
            <span className="truncate">Target: {model.target_column}</span>
          </div>
        )}
      </div>

      <div className="mt-3 pt-2.5 border-t border-teal-400/15 flex items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-3 font-mono">
          <span className="text-[#b8dbe6]">
            Acc: <strong className="text-white">{model.accuracy != null ? `${(model.accuracy * 100).toFixed(1)}%` : '—'}</strong>
          </span>
          <span className="text-[#b8dbe6]">
            F1: <strong className="text-[#4dd8e6]">{model.f1_score != null ? `${(model.f1_score * 100).toFixed(1)}%` : '—'}</strong>
          </span>
        </div>
        <StatusBadge
          status={model.is_loaded ? 'success' : 'neutral'}
          label={model.is_loaded ? 'Loaded' : 'Ready'}
        />
      </div>
    </button>
  );
}

export default function EvaluationPage() {
  const storeModels = useAppStore((s) => s.models);
  const { models, selectedModelId, setSelectedModelId, fetchList, fetchMetrics, loading } =
    useModels();
  const [activeModelId, setActiveModelId] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<(ModelMetrics & { false_positive_rate?: number; precision_recall_curve?: { recall: number[]; precision: number[]; average_precision?: number } }) | null>(null);
  const [metricsLoading, setMetricsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<EvalTab>('metrics');
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const refreshRegistry = async () => {
    await fetchList();
    try {
      const aegisRes = await aegisApi.listModels();
      setActiveModelId(aegisRes.active_model_id ?? null);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    refreshRegistry();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSelectModel = async (id: string) => {
    setSelectedModelId(id);
    setMetrics(null);
    setError(null);
    setMetricsLoading(true);
    try {
      const m = await fetchMetrics(id);
      setMetrics(m as typeof metrics);
    } catch (err) {
      setError(isAppError(err) ? err.message : 'Failed to load evaluation metrics.');
    } finally {
      setMetricsLoading(false);
    }
  };

  // Auto-select active or latest model so the page is immediately filled
  useEffect(() => {
    if (models.length > 0 && !selectedModelId) {
      const preferred =
        (activeModelId && models.find((m) => m.model_id === activeModelId)?.model_id) ||
        models[0].model_id;
      handleSelectModel(preferred);
    }
    if (models.length > 0 && compareIds.length === 0) {
      setCompareIds(models.slice(0, 4).map((m) => m.model_id));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [models, activeModelId]);

  const handleActivate = async () => {
    if (!selectedModelId) return;
    await aegisApi.activateModel(selectedModelId);
    setActiveModelId(selectedModelId);
    toast.success(`Activated model ${selectedModelId}`);
    refreshRegistry();
  };

  const handleLoadModel = async () => {
    if (!selectedModelId) return;
    await modelsApi.load(selectedModelId);
    toast.success(`Loaded ${selectedModelId} into memory`);
    refreshRegistry();
  };

  const handleDeleteModel = async () => {
    if (!selectedModelId) return;
    await modelsApi.remove(selectedModelId);
    toast.success(`Deleted ${selectedModelId}`);
    setSelectedModelId(null);
    setMetrics(null);
    refreshRegistry();
  };

  const TABS: { id: EvalTab; label: string; disabled?: boolean }[] = [
    { id: 'metrics', label: 'Metrics & Summary' },
    { id: 'charts', label: 'Confusion, ROC & PR Curves', disabled: !metrics },
    { id: 'importance', label: 'Feature Importance', disabled: !metrics },
    { id: 'compare', label: `Compare Models (${models.length})` },
  ];

  const prCurveData =
    metrics?.precision_recall_curve?.recall?.map((r, i) => ({
      recall: Number(r.toFixed(3)),
      precision: Number((metrics.precision_recall_curve?.precision?.[i] ?? 0).toFixed(3)),
    })) ?? [];

  const compareChartData = models
    .filter((m) => compareIds.includes(m.model_id))
    .map((m) => ({
      name: `${m.model_type === 'xgboost' ? 'XGB' : 'RF'} (${m.model_id.slice(-6)})`,
      accuracy: Number(((m.accuracy ?? 0) * 100).toFixed(1)),
      f1_score: Number(((m.f1_score ?? 0) * 100).toFixed(1)),
    }));

  return (
    <PageGuide
      tagline="Manage registered XGBoost & Random Forest models, activate the production detector, inspect held-out metrics & curves, and compare models side-by-side."
      prerequisites={[
        {
          label: 'No trained models yet — train a model first.',
          to: '/training',
          ctaText: 'Go to Training',
          met: storeModels.length > 0,
        },
      ]}
      howItWorksContent={
        <ol className="list-decimal list-inside space-y-1.5 text-sm text-[#b8dbe6]">
          <li><strong className="text-white">Select any model card</strong> to inspect its held-out metrics, confusion matrix, ROC/PR curves, and feature importances.</li>
          <li><strong className="text-white">Set Active Model</strong> makes that detector the default across Threat Detection, Threat Intelligence, and Batch Analysis.</li>
          <li><strong className="text-white">Compare Models</strong> compares Accuracy and F1-Score across your registered models.</li>
        </ol>
      }
    >
      <div className="space-y-6 w-full animate-fade-in">
        {/* Top Action Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="aegis-pill rounded-full px-3.5 py-1.5 text-[#b8dbe6]">
              Registered Models: <strong className="text-white">{models.length}</strong>
            </span>
            {activeModelId && (
              <span className="aegis-pill rounded-full px-3.5 py-1.5 text-emerald-300 font-mono">
                Active: {activeModelId}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {selectedModelId && (
              <>
                <button
                  onClick={handleActivate}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-gradient-to-r from-[#2ec4d6] to-[#1a8a9c] hover:brightness-110 text-[#031016] font-bold text-xs"
                >
                  <CheckCircle2 size={14} /> Set Active Model
                </button>
                <button
                  onClick={handleLoadModel}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl aegis-pill text-xs text-[#d6ecf2] hover:text-white"
                >
                  <Cpu size={13} /> Load in Memory
                </button>
                <button
                  onClick={handleDeleteModel}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-red-500/35 bg-red-500/10 hover:bg-red-500/20 text-xs text-red-300"
                >
                  <Trash2 size={13} /> Delete
                </button>
              </>
            )}
            {metrics && (
              <ExportButton
                data={metrics}
                filename={`metrics_${selectedModelId?.slice(0, 8) ?? 'model'}`}
                label="Export metrics"
              />
            )}
            <button
              onClick={refreshRegistry}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl aegis-pill text-xs text-[#d6ecf2] hover:text-white"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
              Refresh
            </button>
          </div>
        </div>

        {/* Full-Width Model Registry Grid */}
        <div className="space-y-2.5">
          <label className="text-[#b8dbe6] text-xs uppercase tracking-wider font-semibold block">
            Model Registry ({models.length})
          </label>
          {models.length === 0 ? (
            <EmptyState title="No models yet" description="Train a model first" />
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3.5">
              {models.map((m, i) => (
                <ModelCard
                  key={m.model_id}
                  model={m}
                  selected={selectedModelId === m.model_id}
                  isActive={activeModelId === m.model_id}
                  index={i}
                  onClick={() => handleSelectModel(m.model_id)}
                />
              ))}
            </div>
          )}
        </div>

        {error && (
          <ErrorPanel
            message={error}
            onRetry={() => {
              setError(null);
              if (selectedModelId) handleSelectModel(selectedModelId);
            }}
          />
        )}

        {metricsLoading && <LoadingSkeleton lines={5} />}

        {/* Full-Width Evaluation & Comparison Panel */}
        {!metricsLoading && (metrics || activeTab === 'compare') && (
          <div className="aegis-glass rounded-2xl p-5 space-y-5">
            <div className="flex flex-wrap items-center gap-1 border-b border-teal-400/15 pb-2">
              {TABS.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => !tab.disabled && setActiveTab(tab.id)}
                  disabled={tab.disabled}
                  className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
                    activeTab === tab.id
                      ? 'bg-gradient-to-r from-[#2ba9bb] to-[#1a7384] text-white shadow'
                      : tab.disabled
                        ? 'text-gray-600 cursor-not-allowed'
                        : 'text-[#8cb2bf] hover:text-white'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {activeTab === 'metrics' && metrics && (
              <div className="space-y-4">
                <MetricsCards metrics={metrics} />
                {metrics.false_positive_rate !== undefined && metrics.false_positive_rate !== null && (
                  <div className="rounded-xl bg-[#061821] border border-teal-400/15 px-4 py-3 text-xs flex items-center justify-between">
                    <span className="text-[#8cb2bf]">Held-Out False Positive Rate (FPR)</span>
                    <span className="font-mono text-[#e0b589] font-bold">
                      {(metrics.false_positive_rate * 100).toFixed(2)}%
                    </span>
                  </div>
                )}
                <HowItWorks title="Understanding classification metrics">
                  <p>
                    <strong className="text-white">Accuracy</strong> — fraction of all held-out predictions correct.
                  </p>
                  <p>
                    <strong className="text-white">Precision</strong> — fraction of predicted attacks that are true attacks (low false alarms).
                  </p>
                  <p>
                    <strong className="text-white">Recall</strong> — fraction of actual attacks detected (fewer missed intrusions).
                  </p>
                  <p>
                    <strong className="text-white">F1 Score</strong> — harmonic mean of Precision and Recall.
                  </p>
                </HowItWorks>
              </div>
            )}

            {activeTab === 'charts' && metrics && (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                {metrics.confusion_matrix && (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-medium text-white">Confusion Matrix</h3>
                      <ExportButton
                        data={metrics.confusion_matrix}
                        filename="confusion_matrix"
                        format="json"
                        label="Export"
                      />
                    </div>
                    <ConfusionMatrix
                      matrix={metrics.confusion_matrix}
                      classNames={metrics.class_names}
                    />
                  </div>
                )}
                {metrics.roc_curve && (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-medium text-white">ROC Curve</h3>
                      <ExportButton
                        data={{ fpr: metrics.roc_curve.fpr, tpr: metrics.roc_curve.tpr }}
                        filename="roc_curve"
                        format="json"
                        label="Export"
                      />
                    </div>
                    <ROCCurve
                      fpr={metrics.roc_curve.fpr}
                      tpr={metrics.roc_curve.tpr}
                      auc={metrics.roc_auc}
                    />
                  </div>
                )}
                <div className="space-y-2">
                  <h3 className="text-sm font-medium text-white">
                    Precision-Recall Curve{' '}
                    {metrics.precision_recall_curve?.average_precision != null && (
                      <span className="text-xs font-mono text-[#4dd8e6]">
                        (AP={metrics.precision_recall_curve.average_precision})
                      </span>
                    )}
                  </h3>
                  {prCurveData.length > 0 ? (
                    <div className="h-64 rounded-xl bg-[#061821] border border-teal-400/15 p-3">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={prCurveData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(94, 189, 206, 0.12)" />
                          <XAxis dataKey="recall" stroke="#7ea4b2" fontSize={11} />
                          <YAxis domain={[0, 1]} stroke="#7ea4b2" fontSize={11} />
                          <Tooltip contentStyle={{ backgroundColor: '#071c26', borderColor: '#1f5366' }} />
                          <Line type="monotone" dataKey="precision" stroke="#34d399" strokeWidth={2} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <div className="h-64 rounded-xl bg-[#061821] border border-teal-400/15 flex items-center justify-center text-xs text-[#7ca4b3] p-4 text-center">
                      PR curve is generated on newly trained models; retrain to view PR curve data.
                    </div>
                  )}
                </div>
              </div>
            )}

            {activeTab === 'importance' && metrics?.feature_importances && (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-medium text-white">Feature Importances</h3>
                  <ExportButton
                    data={metrics.feature_importances}
                    filename="feature_importances"
                    format="csv"
                    label="Export CSV"
                  />
                </div>
                <FeatureImportance features={metrics.feature_importances} />
              </div>
            )}

            {activeTab === 'compare' && (
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2">
                  {models.map((m) => {
                    const checked = compareIds.includes(m.model_id);
                    return (
                      <button
                        key={m.model_id}
                        onClick={() =>
                          setCompareIds((prev) =>
                            checked ? prev.filter((id) => id !== m.model_id) : [...prev, m.model_id],
                          )
                        }
                        className={`px-3 py-1.5 rounded-full text-xs font-mono border transition-colors ${
                          checked
                            ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                            : 'bg-[#061821] border-teal-400/15 text-[#8cb2bf]'
                        }`}
                      >
                        {m.model_id}
                      </button>
                    );
                  })}
                </div>

                {compareChartData.length > 0 && (
                  <div className="h-72 rounded-xl bg-[#061821] border border-teal-400/15 p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={compareChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(94, 189, 206, 0.12)" />
                        <XAxis dataKey="name" stroke="#7ea4b2" fontSize={11} />
                        <YAxis domain={[0, 100]} stroke="#7ea4b2" fontSize={11} unit="%" />
                        <Tooltip contentStyle={{ backgroundColor: '#071c26', borderColor: '#1f5366' }} />
                        <Legend />
                        <Bar dataKey="accuracy" name="Accuracy (%)" fill="#2ec4d6" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="f1_score" name="F1-Score (%)" fill="#e0b589" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </PageGuide>
  );
}

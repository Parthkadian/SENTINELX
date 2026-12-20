import { useEffect, useState } from 'react';
import { FlaskConical, GitCompare, RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useExperiments } from '@/hooks/useExperiments';
import { aegisApi, type TrackingExperimentsResponse } from '@/api/aegis';
import { ExperimentsTable } from '@/components/experiments/ExperimentsTable';
import { EmptyState } from '@/components/common/EmptyState';
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton';

export default function ExperimentsPage() {
  const { experiments, loading, fetchList, deleteExperiment } = useExperiments();
  const [tracking, setTracking] = useState<TrackingExperimentsResponse | null>(null);
  const [tab, setTab] = useState<'mlflow' | 'json' | 'postgres'>('mlflow');
  const [compareIds, setCompareIds] = useState<string[]>([]);

  const refreshAll = async () => {
    fetchList();
    try {
      const tr = await aegisApi.getTrackingExperiments();
      setTracking(tr);
    } catch {
      // handled
    }
  };

  useEffect(() => {
    refreshAll();
  }, [fetchList]);

  const toggleCompare = (runId: string) => {
    setCompareIds((prev) =>
      prev.includes(runId) ? prev.filter((id) => id !== runId) : [...prev, runId].slice(-3),
    );
  };

  const selectedRuns = experiments.filter((e) => compareIds.includes(e.run_id));
  const mlflowRuns = tracking?.mlflow?.runs ?? [];
  const jsonRuns = tracking?.json_experiments ?? [];

  const chartData = (jsonRuns.length > 0 ? jsonRuns : experiments.map((e) => ({
    run_id: e.run_id,
    model_type: e.model_type,
    accuracy: e.metrics?.accuracy ?? 0,
    f1_score: e.metrics?.f1_score ?? 0,
    precision: e.metrics?.precision ?? 0,
    recall: e.metrics?.recall ?? 0,
  }))).slice(0, 10).map((r) => ({
    name: `${String(r.model_type)} (${String(r.run_id).slice(0, 6)})`,
    accuracy: Number(r.accuracy ?? 0),
    f1_score: Number(r.f1_score ?? 0),
    precision: Number(r.precision ?? 0),
    recall: Number(r.recall ?? 0),
  }));

  return (
    <div className="space-y-6 w-full animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-xs text-[#8cb2bf] font-mono">
          MLflow Experiment: {tracking?.mlflow_info?.experiment_name ?? 'SENTINELX-NIDS'} | URI:{' '}
          {tracking?.mlflow_info?.tracking_uri ?? '—'}
        </p>

        <div className="flex items-center gap-3">
          {compareIds.length > 1 && (
            <div className="flex items-center gap-2 text-xs text-cyan-400">
              <GitCompare size={13} />
              Comparing {compareIds.length} runs
            </div>
          )}
          <button
            onClick={refreshAll}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 border border-gray-700 text-xs text-gray-200"
          >
            <RefreshCw size={13} /> Refresh
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-gray-800 pb-2">
        <button
          onClick={() => setTab('mlflow')}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium ${tab === 'mlflow' ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40' : 'text-gray-400 hover:text-white'}`}
        >
          MLflow Runs ({mlflowRuns.length})
        </button>
        <button
          onClick={() => setTab('json')}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium ${tab === 'json' ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40' : 'text-gray-400 hover:text-white'}`}
        >
          JSON Records ({jsonRuns.length})
        </button>
        <button
          onClick={() => setTab('postgres')}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-medium ${tab === 'postgres' ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40' : 'text-gray-400 hover:text-white'}`}
        >
          PostgreSQL History ({experiments.length})
        </button>
      </div>

      {tab === 'mlflow' && (
        <div className="aegis-glass rounded-2xl p-4 overflow-x-auto">
          {mlflowRuns.length === 0 ? (
            <EmptyState
              title="No MLflow runs logged yet"
              description="Train a Random Forest or XGBoost model to log parameters, metrics, and preprocessing/model artifacts to MLflow."
            />
          ) : (
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left py-2">Run Name</th>
                  <th className="text-left py-2">MLflow Run ID</th>
                  <th className="text-left py-2">Model</th>
                  <th className="text-left py-2">Dataset</th>
                  <th className="text-right py-2">Accuracy</th>
                  <th className="text-right py-2">F1-Score</th>
                  <th className="text-right py-2">ROC-AUC</th>
                  <th className="text-left py-2 pl-4">Artifacts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/60">
                {mlflowRuns.map((r) => (
                  <tr key={r.mlflow_run_id} className="hover:bg-gray-800/40">
                    <td className="py-2 text-white font-medium">{r.run_name}</td>
                    <td className="py-2 font-mono text-gray-400">{r.mlflow_run_id.slice(0, 12)}</td>
                    <td className="py-2 text-cyan-300">{r.params?.model_type ?? '—'}</td>
                    <td className="py-2 text-gray-300">{r.params?.dataset_filename ?? '—'}</td>
                    <td className="py-2 text-right font-mono text-white">{r.metrics?.accuracy?.toFixed(4) ?? '—'}</td>
                    <td className="py-2 text-right font-mono text-white">{r.metrics?.f1_score?.toFixed(4) ?? '—'}</td>
                    <td className="py-2 text-right font-mono text-emerald-400">{r.metrics?.roc_auc?.toFixed(4) ?? '—'}</td>
                    <td className="py-2 pl-4 text-gray-400 font-mono">{r.artifacts.join(', ') || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === 'json' && (
        <div className="aegis-glass rounded-2xl p-4 overflow-x-auto">
          {jsonRuns.length === 0 ? (
            <EmptyState
              title="No JSON tracking records yet"
              description="Train a model to generate structured JSON experiment records."
            />
          ) : (
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left py-2">Run ID</th>
                  <th className="text-left py-2">Model ID</th>
                  <th className="text-left py-2">Type</th>
                  <th className="text-left py-2">Dataset</th>
                  <th className="text-right py-2">Accuracy</th>
                  <th className="text-right py-2">F1</th>
                  <th className="text-right py-2">FPR</th>
                  <th className="text-left py-2 pl-4">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/60">
                {jsonRuns.map((r, i) => (
                  <tr key={String(r.run_id ?? i)}>
                    <td className="py-2 font-mono text-gray-400">{String(r.run_id ?? '').slice(0, 10)}</td>
                    <td className="py-2 font-mono text-cyan-300">{String(r.model_id ?? '—')}</td>
                    <td className="py-2 text-white">{String(r.model_type ?? '—')}</td>
                    <td className="py-2 text-gray-300">{String(r.dataset_filename ?? '—')}</td>
                    <td className="py-2 text-right font-mono text-white">{String(r.accuracy ?? '—')}</td>
                    <td className="py-2 text-right font-mono text-white">{String(r.f1_score ?? '—')}</td>
                    <td className="py-2 text-right font-mono text-amber-300">{String(r.false_positive_rate ?? '—')}</td>
                    <td className="py-2 pl-4 text-gray-400 font-mono">{String(r.timestamp ?? '').slice(0, 19)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === 'postgres' && (
        loading ? (
          <LoadingSkeleton lines={5} />
        ) : experiments.length === 0 ? (
          <EmptyState title="No experiments yet" description="Train a model to create an experiment run" />
        ) : (
          <ExperimentsTable
            experiments={experiments}
            onDelete={deleteExperiment}
            compareIds={compareIds}
            onToggleCompare={toggleCompare}
          />
        )
      )}

      {chartData.length > 0 && (
        <div className="rounded-xl bg-gray-900 border border-gray-800 p-5">
          <h2 className="text-sm font-semibold text-white mb-3">Experiment Run Comparison</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                <XAxis dataKey="name" stroke="#9ca3af" fontSize={11} />
                <YAxis domain={[0, 1]} stroke="#9ca3af" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                <Legend />
                <Bar dataKey="accuracy" name="Accuracy" fill="#38bdf8" />
                <Bar dataKey="f1_score" name="F1-Score" fill="#10b981" />
                <Bar dataKey="precision" name="Precision" fill="#a855f7" />
                <Bar dataKey="recall" name="Recall" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {compareIds.length >= 2 && (
        <div className="bg-gray-800 rounded-xl p-5">
          <h2 className="text-gray-300 text-sm font-medium mb-4">Side-by-Side Comparison</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-gray-400 text-xs">
                  <th className="text-left px-3 py-2">Metric</th>
                  {selectedRuns.map((r) => (
                    <th key={r.run_id} className="text-right px-3 py-2 font-mono">
                      {r.model_type}/{r.run_id.slice(0, 8)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700/50">
                {(['accuracy', 'precision', 'recall', 'f1_score', 'roc_auc'] as const).map((m) => (
                  <tr key={m} className="hover:bg-gray-700/30">
                    <td className="px-3 py-2 text-gray-300 uppercase text-xs tracking-wider">{m}</td>
                    {selectedRuns.map((r) => {
                      const v = r.metrics?.[m];
                      const best = v !== undefined && v === Math.max(...selectedRuns.map((sr) => sr.metrics?.[m] ?? 0));
                      return (
                        <td
                          key={r.run_id}
                          className={`px-3 py-2 text-right font-mono ${best ? 'text-cyan-400 font-bold' : 'text-gray-300'}`}
                        >
                          {v !== undefined ? v.toFixed(4) : '—'}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

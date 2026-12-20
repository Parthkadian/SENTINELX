import { useEffect, useState } from 'react';
import { BarChart3, Upload } from 'lucide-react';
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
import { aegisApi, type BatchProfileResponse } from '@/api/aegis';
import { datasetsApi } from '@/api';
import type { DatasetListItem } from '@/types';
import toast from 'react-hot-toast';

type AnalyticsTab = 'profile' | 'correlation' | 'outliers' | 'trends' | 'bi';

export default function AnalyticsHubPage() {
  const [sourceMode, setSourceMode] = useState<'file' | 'dataset'>('file');
  const [file, setFile] = useState<File | null>(null);
  const [datasets, setDatasets] = useState<DatasetListItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState('');
  const [targetColumn, setTargetColumn] = useState('');
  const [iqrMult, setIqrMult] = useState(1.5);
  const [includeAi, setIncludeAi] = useState(true);
  const [loading, setLoading] = useState(false);
  const [profile, setProfile] = useState<BatchProfileResponse | null>(null);
  const [activeTab, setActiveTab] = useState<AnalyticsTab>('profile');

  useEffect(() => {
    datasetsApi
      .list()
      .then((list) => {
        setDatasets(list);
        if (list.length > 0) setSelectedDatasetId(list[0].dataset_id);
      })
      .catch(() => {});
  }, []);

  const runProfile = async () => {
    setLoading(true);
    try {
      let res: BatchProfileResponse;
      if (sourceMode === 'file') {
        if (!file) {
          toast.error('Upload a CSV file first.');
          setLoading(false);
          return;
        }
        res = await aegisApi.batchProfileFile(file, {
          targetColumn: targetColumn.trim() || undefined,
          includeAiSummary: includeAi,
          iqrMultiplier: iqrMult,
        });
      } else {
        if (!selectedDatasetId) {
          toast.error('Select a registered dataset.');
          setLoading(false);
          return;
        }
        res = await aegisApi.batchProfileDataset(selectedDatasetId, {
          targetColumn: targetColumn.trim() || undefined,
          includeAiSummary: includeAi,
          iqrMultiplier: iqrMult,
        });
      }
      setProfile(res);
      toast.success('Analytics profile completed.');
    } finally {
      setLoading(false);
    }
  };

  const corrColor = (v: number) => {
    const abs = Math.min(Math.abs(v), 1);
    if (v >= 0) return `rgba(56, 189, 248, ${0.12 + abs * 0.75})`;
    return `rgba(239, 68, 68, ${0.12 + abs * 0.75})`;
  };

  return (
    <div className="space-y-6 w-full animate-fade-in">
      <div>
        <p className="text-sm text-[#98bac6]">
          Statistical profiling, missing-value diagnostics, correlation heatmap, IQR outlier detection, threat trends, and Groq business intelligence
        </p>
      </div>

      {/* Controls */}
      <div className="aegis-glass rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2 text-xs text-gray-200 cursor-pointer">
            <input type="radio" checked={sourceMode === 'file'} onChange={() => setSourceMode('file')} />
            Upload CSV File
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-200 cursor-pointer">
            <input type="radio" checked={sourceMode === 'dataset'} onChange={() => setSourceMode('dataset')} />
            Existing Registered Dataset ({datasets.length})
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-300 ml-auto cursor-pointer">
            <input type="checkbox" checked={includeAi} onChange={(e) => setIncludeAi(e.target.checked)} />
            Generate Groq Business Intelligence
          </label>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <div className="md:col-span-2">
            {sourceMode === 'file' ? (
              <label className="flex items-center gap-2 bg-gray-950 border border-dashed border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-300 cursor-pointer">
                <Upload size={15} className="text-cyan-400" />
                <span className="truncate">{file ? file.name : 'Choose CSV file for profiling'}</span>
                <input type="file" accept=".csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="hidden" />
              </label>
            ) : (
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100"
              >
                {datasets.map((d) => (
                  <option key={d.dataset_id} value={d.dataset_id}>
                    {d.filename} ({d.row_count.toLocaleString()} rows)
                  </option>
                ))}
              </select>
            )}
          </div>

          <div>
            <label className="text-xs text-gray-400 block mb-1">Target Column (optional)</label>
            <input
              type="text"
              placeholder="label or attack_cat"
              value={targetColumn}
              onChange={(e) => setTargetColumn(e.target.value)}
              className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100"
            />
          </div>

          <div className="flex gap-2 items-end">
            <div className="w-24">
              <label className="text-xs text-gray-400 block mb-1">IQR k</label>
              <input
                type="number"
                step={0.25}
                min={1}
                max={5}
                value={iqrMult}
                onChange={(e) => setIqrMult(Number(e.target.value))}
                className="w-full bg-gray-950 border border-gray-700 rounded-lg px-2 py-2 text-xs text-gray-100"
              />
            </div>
            <button
              onClick={runProfile}
              disabled={loading}
              className="flex-1 py-2 px-4 rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-gray-950 font-semibold text-xs"
            >
              {loading ? 'Profiling...' : 'Run Profile'}
            </button>
          </div>
        </div>
      </div>

      {profile && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Rows</span>
              <p className="text-2xl font-bold text-white">{profile.profile.row_count.toLocaleString()}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Columns</span>
              <p className="text-2xl font-bold text-white">{profile.profile.column_count}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Missing Cells</span>
              <p className="text-2xl font-bold text-amber-400">{profile.profile.total_missing_values.toLocaleString()}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Duplicates</span>
              <p className="text-2xl font-bold text-gray-200">{profile.profile.duplicate_rows.toLocaleString()}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Attack Rate</span>
              <p className="text-2xl font-bold text-red-400">{profile.trends.attack_percentage}%</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 border-b border-gray-800 pb-2">
            {(
              [
                ['profile', 'Dataset Profile'],
                ['correlation', 'Correlation Heatmap'],
                ['outliers', 'IQR Outliers'],
                ['trends', 'Attack & Feature Trends'],
                ['bi', 'Groq Business Intelligence'],
              ] as const
            ).map(([k, lbl]) => (
              <button
                key={k}
                onClick={() => setActiveTab(k)}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-medium ${activeTab === k ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40' : 'text-gray-400 hover:text-white'}`}
              >
                {lbl}
              </button>
            ))}
          </div>

          {activeTab === 'profile' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-xl bg-gray-900 border border-gray-800 p-4 overflow-auto max-h-96">
                <h3 className="text-sm font-semibold text-white mb-3">Numerical Feature Statistics</h3>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-gray-400 border-b border-gray-800">
                      <th className="text-left py-1.5">Feature</th>
                      <th className="text-right py-1.5">Mean</th>
                      <th className="text-right py-1.5">Std</th>
                      <th className="text-right py-1.5">Median</th>
                      <th className="text-right py-1.5">Max</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {profile.profile.numerical_statistics.map((s) => (
                      <tr key={s.feature}>
                        <td className="py-1.5 font-mono text-white">{s.feature}</td>
                        <td className="py-1.5 text-right font-mono text-gray-300">{s.mean ?? '—'}</td>
                        <td className="py-1.5 text-right font-mono text-gray-400">{s.std ?? '—'}</td>
                        <td className="py-1.5 text-right font-mono text-gray-300">{s.median ?? '—'}</td>
                        <td className="py-1.5 text-right font-mono text-cyan-300">{s.max ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="rounded-xl bg-gray-900 border border-gray-800 p-4 overflow-auto max-h-96">
                <h3 className="text-sm font-semibold text-white mb-3">Missing Values & Data Types</h3>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-gray-400 border-b border-gray-800">
                      <th className="text-left py-1.5">Column</th>
                      <th className="text-left py-1.5">DType</th>
                      <th className="text-right py-1.5">Missing</th>
                      <th className="text-right py-1.5">Missing %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {Object.entries(profile.profile.missing_values).map(([col, mv]) => (
                      <tr key={col}>
                        <td className="py-1.5 font-mono text-white">{col}</td>
                        <td className="py-1.5 text-gray-400">{profile.profile.dtypes[col]}</td>
                        <td className="py-1.5 text-right font-mono text-amber-300">{mv.missing_count}</td>
                        <td className="py-1.5 text-right font-mono text-gray-300">{mv.missing_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'correlation' && (
            <div className="space-y-5">
              <div className="rounded-xl bg-gray-900 border border-gray-800 p-4 overflow-auto">
                <h3 className="text-sm font-semibold text-white mb-3">Numerical Correlation Matrix</h3>
                {profile.correlation.features.length > 1 ? (
                  <table className="text-[10px] font-mono border-collapse">
                    <thead>
                      <tr>
                        <th className="p-1" />
                        {profile.correlation.features.map((f) => (
                          <th key={f} className="p-1 text-gray-400 font-normal rotate-0 max-w-[70px] truncate" title={f}>
                            {f}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {profile.correlation.features.map((rowFeat, i) => (
                        <tr key={rowFeat}>
                          <td className="p-1 text-gray-300 pr-2 text-right">{rowFeat}</td>
                          {profile.correlation.matrix[i].map((val, j) => (
                            <td
                              key={j}
                              style={{ backgroundColor: corrColor(val) }}
                              className="p-1.5 text-center text-white border border-gray-950/60"
                              title={`${rowFeat} vs ${profile.correlation.features[j]}: ${val}`}
                            >
                              {val.toFixed(2)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="text-xs text-gray-500">Not enough numerical columns for correlation matrix.</p>
                )}
              </div>

              <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                <h3 className="text-sm font-semibold text-white mb-3">
                  Strongly Correlated Feature Pairs (|r| &gt;= {profile.correlation.threshold})
                </h3>
                {profile.correlation.strong_correlations.length > 0 ? (
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-gray-400 border-b border-gray-800">
                        <th className="text-left py-1.5">Feature A</th>
                        <th className="text-left py-1.5">Feature B</th>
                        <th className="text-right py-1.5">Correlation</th>
                        <th className="text-right py-1.5">Direction</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/60">
                      {profile.correlation.strong_correlations.map((p, idx) => (
                        <tr key={idx}>
                          <td className="py-1.5 font-mono text-white">{p.feature_a}</td>
                          <td className="py-1.5 font-mono text-white">{p.feature_b}</td>
                          <td className="py-1.5 text-right font-mono text-cyan-300">{p.correlation}</td>
                          <td className="py-1.5 text-right text-gray-300">{p.direction}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="text-xs text-gray-500">No strongly correlated pairs exceeded threshold.</p>
                )}
              </div>
            </div>
          )}

          {activeTab === 'outliers' && (
            <div className="space-y-5">
              {profile.outliers.top_outlier_features.length > 0 && (
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                  <h3 className="text-sm font-semibold text-white mb-3">Top Numerical Features by Outlier Percentage (%)</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={profile.outliers.top_outlier_features} layout="vertical" margin={{ left: 30 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                        <XAxis type="number" stroke="#9ca3af" fontSize={11} />
                        <YAxis type="category" dataKey="feature" stroke="#d1d5db" fontSize={11} width={110} />
                        <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                        <Bar dataKey="outlier_pct" fill="#ef4444" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}

              <div className="rounded-xl bg-gray-900 border border-gray-800 p-4 overflow-auto">
                <h3 className="text-sm font-semibold text-white mb-3">
                  IQR Outlier Bounds (k = {profile.outliers.iqr_multiplier})
                </h3>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-gray-400 border-b border-gray-800">
                      <th className="text-left py-1.5">Feature</th>
                      <th className="text-right py-1.5">Q1</th>
                      <th className="text-right py-1.5">Q3</th>
                      <th className="text-right py-1.5">IQR</th>
                      <th className="text-right py-1.5">Lower Bound</th>
                      <th className="text-right py-1.5">Upper Bound</th>
                      <th className="text-right py-1.5">Outliers</th>
                      <th className="text-right py-1.5">%</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {profile.outliers.features.map((o) => (
                      <tr key={o.feature}>
                        <td className="py-1.5 font-mono text-white">{o.feature}</td>
                        <td className="py-1.5 text-right font-mono text-gray-300">{o.q1}</td>
                        <td className="py-1.5 text-right font-mono text-gray-300">{o.q3}</td>
                        <td className="py-1.5 text-right font-mono text-gray-400">{o.iqr}</td>
                        <td className="py-1.5 text-right font-mono text-gray-400">{o.lower_bound}</td>
                        <td className="py-1.5 text-right font-mono text-gray-400">{o.upper_bound}</td>
                        <td className="py-1.5 text-right font-mono text-red-400">{o.outlier_count}</td>
                        <td className="py-1.5 text-right font-mono text-amber-300">{o.outlier_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'trends' && (
            <div className="space-y-5">
              {profile.trends.feature_trends.length > 0 ? (
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                  <h3 className="text-sm font-semibold text-white mb-3">Normal vs Attack Mean Feature Comparison</h3>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={profile.trends.feature_trends.slice(0, 10)}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                        <XAxis dataKey="feature" stroke="#9ca3af" fontSize={11} />
                        <YAxis stroke="#9ca3af" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                        <Legend />
                        <Bar dataKey="normal_mean" name="Normal Mean" fill="#10b981" />
                        <Bar dataKey="attack_mean" name="Attack Mean" fill="#ef4444" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-gray-500">Both Normal and Attack records are required to compute feature shifts.</p>
              )}
            </div>
          )}

          {activeTab === 'bi' && (
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-5 space-y-4">
              {profile.business_intelligence ? (
                <>
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white">
                      Groq Business Intelligence Report ({profile.business_intelligence.source})
                    </h3>
                  </div>
                  <p className="text-xs text-amber-300/90 bg-amber-500/10 border border-amber-500/30 rounded px-3 py-2">
                    {profile.business_intelligence.disclaimer}
                  </p>
                  <p className="text-sm text-gray-100 leading-relaxed">{profile.business_intelligence.executive_overview}</p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs text-gray-300">
                    <div className="bg-gray-950/60 border border-gray-800 rounded p-3.5 space-y-2">
                      <p className="font-semibold text-cyan-400">Dataset Health</p>
                      <p>{profile.business_intelligence.dataset_health}</p>
                      <p className="font-semibold text-cyan-400 pt-1">Outlier Findings</p>
                      <p>{profile.business_intelligence.outlier_findings}</p>
                    </div>
                    <div className="bg-gray-950/60 border border-gray-800 rounded p-3.5 space-y-2">
                      <p className="font-semibold text-cyan-400">Security Implications</p>
                      <p>{profile.business_intelligence.potential_security_implications}</p>
                      <p className="font-semibold text-cyan-400 pt-1">Recommended Analyst Actions</p>
                      <ul className="list-disc list-inside space-y-0.5">
                        {profile.business_intelligence.recommended_analyst_actions.map((a, i) => (
                          <li key={i}>{a}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </>
              ) : (
                <p className="text-xs text-gray-500">AI Business Intelligence summary was disabled for this run.</p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

import { useEffect, useState } from 'react';
import { Download, Layers, Upload } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { aegisApi, type AegisAnalyzeCsvResponse } from '@/api/aegis';
import { RiskBadge } from '@/components/aegis/AegisShared';
import toast from 'react-hot-toast';

const RISK_HEX: Record<string, string> = {
  CRITICAL: '#ef4444',
  HIGH: '#f97316',
  MEDIUM: '#f59e0b',
  LOW: '#10b981',
};

export default function BatchAnalysisPage() {
  const [models, setModels] = useState<Array<{ model_id: string; model_type: string }>>([]);
  const [selectedModelId, setSelectedModelId] = useState('');
  const [maxRows, setMaxRows] = useState(5000);
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AegisAnalyzeCsvResponse | null>(null);
  const [riskFilter, setRiskFilter] = useState<string>('ALL');

  useEffect(() => {
    aegisApi.listModels().then((res) => {
      setModels(res.models);
      setSelectedModelId(res.active_model_id || res.models[0]?.model_id || '');
    });
  }, []);

  const runBatch = async () => {
    if (!file) {
      toast.error('Please upload a CSV file.');
      return;
    }
    setLoading(true);
    try {
      const res = await aegisApi.analyzeCsv(file, selectedModelId || undefined, maxRows);
      setResult(res);
      toast.success(`Batch analysis completed (${res.total_records} rows).`);
    } finally {
      setLoading(false);
    }
  };

  const downloadCsv = () => {
    if (!result) return;
    const headers = ['row_index', 'predicted_class', 'attack_probability', 'confidence', 'risk_level', 'true_label'];
    const lines = [
      headers.join(','),
      ...result.predictions.map((r) =>
        [r.row_index, r.predicted_class, r.attack_probability, r.confidence, r.risk_level, r.true_label ?? ''].join(','),
      ),
    ];
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `sentinelx_batch_${result.analysis_id.slice(0, 8)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const splitData = result
    ? [
        { name: 'Normal', value: result.normal_count, fill: '#10b981' },
        { name: 'Attack', value: result.attack_count, fill: '#ef4444' },
      ]
    : [];

  const catData = Object.entries(result?.attack_category_distribution ?? {}).map(([name, count]) => ({
    name,
    count,
  }));

  const riskData = Object.entries(result?.risk_distribution ?? {}).map(([risk, count]) => ({
    risk,
    count,
    fill: RISK_HEX[risk] ?? '#38bdf8',
  }));

  const filteredPreds = (result?.predictions ?? []).filter(
    (p) => riskFilter === 'ALL' || p.risk_level === riskFilter,
  );

  return (
    <div className="space-y-6 w-full animate-fade-in">
      <div>
        <p className="text-sm text-[#98bac6]">
          Upload network traffic CSVs for batch intrusion detection, attack categorization, representative SHAP, and Groq BI summaries
        </p>
      </div>

      {/* Controls */}
      <div className="aegis-glass rounded-2xl p-5 grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
        <div>
          <label className="text-xs text-gray-400 block mb-1">Detection Model</label>
          <select
            value={selectedModelId}
            onChange={(e) => setSelectedModelId(e.target.value)}
            className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100"
          >
            {models.map((m) => (
              <option key={m.model_id} value={m.model_id}>
                {m.model_id}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-400 block mb-1">Max Rows</label>
          <input
            type="number"
            min={10}
            max={50000}
            value={maxRows}
            onChange={(e) => setMaxRows(Number(e.target.value))}
            className="w-full bg-gray-950 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100"
          />
        </div>
        <div>
          <label className="flex items-center gap-2 bg-gray-950 border border-dashed border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-300 cursor-pointer">
            <Upload size={15} className="text-cyan-400 shrink-0" />
            <span className="truncate">{file ? file.name : 'Select CSV File'}</span>
            <input type="file" accept=".csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="hidden" />
          </label>
        </div>
        <button
          onClick={runBatch}
          disabled={loading || !file}
          className="py-2 px-4 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-gray-950 font-semibold text-sm"
        >
          {loading ? 'Analyzing CSV...' : 'Execute Batch Analysis'}
        </button>
      </div>

      {result && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Total Records</span>
              <p className="text-2xl font-bold text-white">{result.total_records.toLocaleString()}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Normal Traffic</span>
              <p className="text-2xl font-bold text-emerald-400">{result.normal_count.toLocaleString()}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Detected Attacks</span>
              <p className="text-2xl font-bold text-red-400">{result.attack_count.toLocaleString()}</p>
            </div>
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <span className="text-xs text-gray-400">Attack Rate</span>
              <p className="text-2xl font-bold text-amber-400">{result.attack_rate_pct}%</p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <h3 className="text-sm font-semibold text-white mb-2">Normal vs Malicious</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={splitData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78}>
                      {splitData.map((d, i) => (
                        <Cell key={i} fill={d.fill} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <h3 className="text-sm font-semibold text-white mb-2">Attack Category Breakdown</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={catData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis dataKey="name" stroke="#9ca3af" fontSize={11} />
                    <YAxis stroke="#9ca3af" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                    <Bar dataKey="count" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
              <h3 className="text-sm font-semibold text-white mb-2">Risk Severity Breakdown</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={riskData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                    <XAxis dataKey="risk" stroke="#9ca3af" fontSize={11} />
                    <YAxis stroke="#9ca3af" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {riskData.map((d, i) => (
                        <Cell key={i} fill={d.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Intelligence Report */}
          <div className="aegis-glass rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">
                Batch Threat Intelligence Summary ({result.intelligence_report.source})
              </h3>
              {result.evaluation_metrics && (
                <span className="text-xs text-emerald-400 font-mono">
                  Ground-Truth Eval — Acc: {result.evaluation_metrics.accuracy} | F1: {result.evaluation_metrics.f1_score}
                </span>
              )}
            </div>
            <p className="text-xs text-gray-200 leading-relaxed">{result.intelligence_report.executive_overview}</p>
            <p className="text-xs text-gray-400">{result.intelligence_report.outlier_findings}</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1 text-xs text-gray-300">
              <div>
                <p className="font-semibold text-cyan-400 mb-1">Dominant Categories</p>
                <ul className="list-disc list-inside space-y-0.5">
                  {result.intelligence_report.dominant_attack_categories.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-cyan-400 mb-1">Recommended Analyst Actions</p>
                <ul className="list-disc list-inside space-y-0.5">
                  {result.intelligence_report.recommended_analyst_actions.map((a, i) => (
                    <li key={i}>{a}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          {/* Representative SHAP */}
          {result.representative_explanations.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {result.representative_explanations.map((rep) => (
                <div key={rep.row_index} className="rounded-xl bg-gray-900 border border-gray-800 p-3 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-white font-semibold">
                      Row {rep.row_index}: {rep.predicted_class}
                    </span>
                    <RiskBadge risk={rep.risk_level} />
                  </div>
                  {rep.shap_waterfall_base64 && (
                    <img src={rep.shap_waterfall_base64} alt={`SHAP Row ${rep.row_index}`} className="w-full rounded" />
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Table + Download */}
          <div className="aegis-glass rounded-2xl p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-white">Prediction Results</span>
                <select
                  value={riskFilter}
                  onChange={(e) => setRiskFilter(e.target.value)}
                  className="bg-gray-950 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                >
                  <option value="ALL">All Risks</option>
                  <option value="CRITICAL">CRITICAL</option>
                  <option value="HIGH">HIGH</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="LOW">LOW</option>
                </select>
              </div>
              <button
                onClick={downloadCsv}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
              >
                <Download size={14} /> Download Prediction Results (CSV)
              </button>
            </div>
            <div className="max-h-96 overflow-auto">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-gray-900">
                  <tr className="text-gray-400 border-b border-gray-800">
                    <th className="text-left py-2">Row</th>
                    <th className="text-left py-2">Predicted Class</th>
                    <th className="text-right py-2">Attack Prob</th>
                    <th className="text-right py-2">Confidence</th>
                    <th className="text-left py-2 pl-4">True Label</th>
                    <th className="text-right py-2">Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800/60">
                  {filteredPreds.slice(0, 300).map((r) => (
                    <tr key={r.row_index}>
                      <td className="py-1.5 font-mono text-gray-400">{r.row_index}</td>
                      <td className="py-1.5 text-white">{r.predicted_class}</td>
                      <td className="py-1.5 text-right font-mono text-cyan-300">
                        {(r.attack_probability * 100).toFixed(2)}%
                      </td>
                      <td className="py-1.5 text-right font-mono text-gray-300">
                        {(r.confidence * 100).toFixed(2)}%
                      </td>
                      <td className="py-1.5 pl-4 text-gray-400">{r.true_label ?? '—'}</td>
                      <td className="py-1.5 text-right">
                        <RiskBadge risk={r.risk_level} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

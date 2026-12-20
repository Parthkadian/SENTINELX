import { useEffect, useState } from 'react';
import { Activity, Cpu, ShieldAlert, ShieldCheck, Upload } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  aegisApi,
  type AegisAnalyzeCsvResponse,
  type AegisPredictResponse,
} from '@/api/aegis';
import { explainabilityApi } from '@/api';
import { RiskBadge, buildSampleFlow } from '@/components/aegis/AegisShared';
import toast from 'react-hot-toast';

interface ModelListItem {
  model_id: string;
  model_type: string;
  dataset_filename?: string;
  mode?: string;
  accuracy?: number;
  f1_score?: number;
  precision?: number;
  recall?: number;
  roc_auc?: number;
  feature_names: string[];
  is_active?: boolean;
}

export default function ThreatDetectionPage() {
  const [models, setModels] = useState<ModelListItem[]>([]);
  const [selectedModelId, setSelectedModelId] = useState<string>('');
  const [tab, setTab] = useState<'single' | 'csv'>('single');

  const [recordJson, setRecordJson] = useState<string>('{}');
  const [includeShap, setIncludeShap] = useState(true);
  const [runningSingle, setRunningSingle] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [predResult, setPredResult] = useState<AegisPredictResponse | null>(null);
  const [shapValues, setShapValues] = useState<Array<{ feature: string; value: number; shap_value: number; pct_contribution?: number }>>([]);
  const [shapPlotB64, setShapPlotB64] = useState<string | null>(null);

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [runningCsv, setRunningCsv] = useState(false);
  const [csvResult, setCsvResult] = useState<AegisAnalyzeCsvResponse | null>(null);

  useEffect(() => {
    aegisApi.listModels().then((res) => {
      setModels(res.models);
      const chosen = res.active_model_id || res.models[0]?.model_id || '';
      setSelectedModelId(chosen);
      const meta = res.models.find((m) => m.model_id === chosen);
      setRecordJson(JSON.stringify(buildSampleFlow(meta?.feature_names ?? []), null, 2));
    });
  }, []);

  const selectedMeta = models.find((m) => m.model_id === selectedModelId);

  const handleModelChange = (mid: string) => {
    setSelectedModelId(mid);
    setErrorMsg(null);
    const meta = models.find((m) => m.model_id === mid);
    setRecordJson(JSON.stringify(buildSampleFlow(meta?.feature_names ?? []), null, 2));
  };

  const applyPreset = (variant: 'normal' | 'attack') => {
    const feats = selectedMeta?.feature_names ?? [];
    const base = buildSampleFlow(feats);
    if (variant === 'attack') {
      for (const k of Object.keys(base)) {
        if (k === 'proto') base[k] = 'tcp';
        else if (k === 'service') base[k] = 'http';
        else if (k === 'state') base[k] = 'INT';
        else if (typeof base[k] === 'number') {
          base[k] = ['sttl', 'dttl', 'sbytes', 'spkts', 'rate'].includes(k) ? 254 : 0.92;
        }
      }
    } else {
      for (const k of Object.keys(base)) {
        if (typeof base[k] === 'number') base[k] = 0.12;
      }
    }
    setRecordJson(JSON.stringify(base, null, 2));
  };

  const runSingleDetection = async () => {
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(recordJson);
    } catch {
      toast.error('Invalid JSON record.');
      return;
    }
    setRunningSingle(true);
    setErrorMsg(null);
    setPredResult(null);
    setShapValues([]);
    setShapPlotB64(null);
    try {
      const pred = await aegisApi.predictRecord(parsed, selectedModelId || undefined);
      setPredResult(pred);
      if (includeShap && (selectedModelId || pred.model_identifier)) {
        const exp = await explainabilityApi.explain(
          selectedModelId || pred.model_identifier,
          {
            input_row: parsed,
            method: 'shap',
            max_display_features: 10,
          },
        );
        setShapValues(exp.shap?.values ?? []);
        setShapPlotB64(exp.shap?.force_plot_base64 ?? null);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Detection request failed');
    } finally {
      setRunningSingle(false);
    }
  };

  const runCsvDetection = async () => {
    if (!csvFile) {
      toast.error('Select a CSV file first.');
      return;
    }
    setRunningCsv(true);
    try {
      const res = await aegisApi.analyzeCsv(csvFile, selectedModelId || undefined, 5000);
      setCsvResult(res);
      toast.success(`Scanned ${res.total_records} records.`);
    } finally {
      setRunningCsv(false);
    }
  };

  const classProbsData = Object.entries(predResult?.class_probabilities ?? {}).map(([name, val]) => ({
    name,
    pct: Number((val * 100).toFixed(2)),
  }));

  return (
    <div className="space-y-5 w-full animate-fade-in">
      {/* Top Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm text-[#98bac6]">
          Real-time single-flow intrusion scoring, CSV scanning, and local SHAP attribution
        </p>

        <div className="flex items-center gap-3">
          <select
            value={selectedModelId}
            onChange={(e) => handleModelChange(e.target.value)}
            className="aegis-pill rounded-full px-4 py-2 text-xs text-white focus:outline-none min-w-[260px]"
          >
            {models.map((m) => (
              <option key={m.model_id} value={m.model_id} className="bg-[#071c26]">
                {m.model_id} ({m.model_type})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Mode Tabs */}
      <div className="flex gap-2 border-b border-teal-400/15 pb-2.5">
        <button
          onClick={() => setTab('single')}
          className={`px-4 py-2 rounded-xl text-sm font-medium transition-all ${tab === 'single' ? 'bg-gradient-to-r from-[#2ba9bb] to-[#1a7384] text-white shadow-md' : 'text-[#8db2bf] hover:text-white'}`}
        >
          Single Record Detection
        </button>
        <button
          onClick={() => setTab('csv')}
          className={`px-4 py-2 rounded-xl text-sm font-medium transition-all ${tab === 'csv' ? 'bg-gradient-to-r from-[#2ba9bb] to-[#1a7384] text-white shadow-md' : 'text-[#8db2bf] hover:text-white'}`}
        >
          CSV Threat Scan
        </button>
      </div>

      {tab === 'single' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
          {/* Left Panel: JSON Payload Editor */}
          <div className="lg:col-span-5 aegis-glass rounded-2xl p-5 flex flex-col justify-between gap-4">
            <div className="space-y-3 flex-1 flex flex-col">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-white">Network Flow Payload (JSON)</h2>
                <div className="flex items-center gap-2 text-[11px]">
                  <button
                    onClick={() => applyPreset('normal')}
                    className="px-2.5 py-1 rounded-full aegis-pill text-emerald-300 hover:text-white"
                  >
                    Normal Flow
                  </button>
                  <button
                    onClick={() => applyPreset('attack')}
                    className="px-2.5 py-1 rounded-full aegis-pill text-[#f0c78a] hover:text-white"
                  >
                    Attack Flow
                  </button>
                  <button
                    onClick={() => handleModelChange(selectedModelId)}
                    className="text-cyan-400 hover:text-cyan-300 ml-1"
                  >
                    Reset
                  </button>
                </div>
              </div>

              <textarea
                value={recordJson}
                onChange={(e) => setRecordJson(e.target.value)}
                rows={16}
                className="w-full flex-1 min-h-[300px] bg-[#030d12] border border-teal-400/20 rounded-xl p-3.5 font-mono text-xs text-[#d6ecf2] focus:outline-none focus:border-cyan-400/60"
              />
            </div>

            <div className="space-y-3">
              <label className="flex items-center gap-2 text-xs text-[#b5d6e0] cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeShap}
                  onChange={(e) => setIncludeShap(e.target.checked)}
                  className="rounded border-teal-400/30"
                />
                Compute SHAP local feature contributions
              </label>
              <button
                onClick={runSingleDetection}
                disabled={runningSingle || !selectedModelId}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-[#2ec4d6] to-[#1a8a9c] hover:brightness-110 disabled:opacity-50 text-[#031016] font-bold text-sm transition-all shadow-lg shadow-cyan-950/50"
              >
                {runningSingle ? 'Running Detection & SHAP...' : 'Run Threat Detection'}
              </button>
            </div>
          </div>

          {/* Right Panel: Detection Output or Full-Height Model Readiness */}
          <div className="lg:col-span-7 flex flex-col gap-4">
            {errorMsg && (
              <div className="rounded-2xl border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-200">
                <p className="font-semibold text-red-300">Detection Error</p>
                <p className="mt-1">{errorMsg}</p>
              </div>
            )}

            {predResult ? (
              <>
                <div className="aegis-glass rounded-2xl p-5 grid grid-cols-2 sm:grid-cols-4 gap-4">
                  <div>
                    <span className="text-xs text-[#8cb2bf] block">Predicted Class</span>
                    <span className="text-xl font-bold text-white">{predResult.predicted_class}</span>
                  </div>
                  <div>
                    <span className="text-xs text-[#8cb2bf] block">Attack Probability</span>
                    <span className="text-xl font-bold text-[#4dd8e6]">
                      {(predResult.attack_probability * 100).toFixed(2)}%
                    </span>
                  </div>
                  <div>
                    <span className="text-xs text-[#8cb2bf] block">Confidence</span>
                    <span className="text-xl font-bold text-white">
                      {(predResult.confidence * 100).toFixed(2)}%
                    </span>
                  </div>
                  <div>
                    <span className="text-xs text-[#8cb2bf] block mb-1">Risk Level</span>
                    <RiskBadge risk={predResult.risk_level} />
                  </div>
                </div>

                {classProbsData.length > 0 && (
                  <div className="aegis-glass rounded-2xl p-5">
                    <h3 className="text-sm font-semibold text-white mb-3">Class Probability Distribution</h3>
                    <div className="h-36">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={classProbsData} layout="vertical" margin={{ left: 20 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(94, 189, 206, 0.12)" />
                          <XAxis type="number" domain={[0, 100]} stroke="#7ea4b2" fontSize={11} unit="%" />
                          <YAxis type="category" dataKey="name" stroke="#d1eaf2" fontSize={11} width={80} />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#071c26', borderColor: '#1f5366', borderRadius: '10px' }}
                          />
                          <Bar dataKey="pct" radius={[0, 6, 6, 0]}>
                            {classProbsData.map((entry, idx) => (
                              <Cell
                                key={idx}
                                fill={entry.name.toLowerCase() === 'normal' ? '#34d399' : '#2ec4d6'}
                              />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {shapValues.length > 0 && (
                  <div className="aegis-glass rounded-2xl p-5">
                    <h3 className="text-sm font-semibold text-white mb-3">SHAP Feature Contributions</h3>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={[...shapValues].reverse()} layout="vertical" margin={{ left: 30 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(94, 189, 206, 0.12)" />
                          <XAxis type="number" stroke="#7ea4b2" fontSize={11} />
                          <YAxis type="category" dataKey="feature" stroke="#d1eaf2" fontSize={11} width={110} />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#071c26', borderColor: '#1f5366', borderRadius: '10px' }}
                          />
                          <Bar dataKey="shap_value" radius={[0, 4, 4, 0]}>
                            {[...shapValues].reverse().map((v, i) => (
                              <Cell key={i} fill={v.shap_value >= 0 ? '#ef4444' : '#34d399'} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {shapPlotB64 && (
                  <div className="aegis-glass rounded-2xl p-4">
                    <img src={shapPlotB64} alt="SHAP Attribution Plot" className="w-full rounded-xl" />
                  </div>
                )}
              </>
            ) : (
              <div className="aegis-glass rounded-2xl p-6 flex-1 flex flex-col justify-between gap-5">
                <div className="flex items-start justify-between gap-4 border-b border-teal-400/15 pb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-11 h-11 rounded-xl bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center">
                      <Cpu size={20} className="text-[#4dd8e6]" />
                    </div>
                    <div>
                      <p className="text-xs uppercase tracking-wider text-[#7ca4b3]">Detector Ready</p>
                      <h3 className="text-base font-semibold text-white font-mono">
                        {selectedMeta?.model_id ?? 'No Model Selected'}
                      </h3>
                    </div>
                  </div>
                  <span className="aegis-pill rounded-full px-3 py-1 text-xs text-emerald-300 inline-flex items-center gap-1.5">
                    <ShieldCheck size={13} /> {selectedMeta?.model_type ?? 'unknown'}
                  </span>
                </div>

                {/* Selected Model Metrics */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-xl bg-[#061821] border border-teal-400/15 p-3.5">
                    <span className="text-[11px] text-[#7ca4b3] block">Accuracy</span>
                    <span className="text-xl font-bold text-white">
                      {selectedMeta?.accuracy != null ? `${(selectedMeta.accuracy * 100).toFixed(2)}%` : '—'}
                    </span>
                  </div>
                  <div className="rounded-xl bg-[#061821] border border-teal-400/15 p-3.5">
                    <span className="text-[11px] text-[#7ca4b3] block">F1-Score</span>
                    <span className="text-xl font-bold text-[#4dd8e6]">
                      {selectedMeta?.f1_score != null ? `${(selectedMeta.f1_score * 100).toFixed(2)}%` : '—'}
                    </span>
                  </div>
                  <div className="rounded-xl bg-[#061821] border border-teal-400/15 p-3.5">
                    <span className="text-[11px] text-[#7ca4b3] block">ROC-AUC</span>
                    <span className="text-xl font-bold text-[#e0b589]">
                      {selectedMeta?.roc_auc != null ? selectedMeta.roc_auc.toFixed(4) : '—'}
                    </span>
                  </div>
                  <div className="rounded-xl bg-[#061821] border border-teal-400/15 p-3.5">
                    <span className="text-[11px] text-[#7ca4b3] block">Dataset</span>
                    <span className="text-xs font-semibold text-white truncate block mt-1">
                      {selectedMeta?.dataset_filename ?? 'N/A'}
                    </span>
                  </div>
                </div>

                {/* Expected Feature Schema */}
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-[#8cb2bf] flex items-center gap-1.5">
                    <Activity size={13} className="text-[#4dd8e6]" /> Expected Model Features (
                    {selectedMeta?.feature_names?.length ?? 0})
                  </p>
                  <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
                    {(selectedMeta?.feature_names ?? []).map((f) => (
                      <span
                        key={f}
                        className="px-2.5 py-1 rounded-full bg-[#061821] border border-teal-400/15 font-mono text-[11px] text-[#cbe3eb]"
                      >
                        {f}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl bg-[#061821]/80 border border-teal-400/15 p-4 flex items-center gap-3 text-xs text-[#9ac2cf]">
                  <ShieldAlert size={18} className="text-[#4dd8e6] shrink-0" />
                  <span>
                    Choose a preset (<strong className="text-white">Normal Flow</strong> or{' '}
                    <strong className="text-white">Attack Flow</strong>) or customize the JSON payload on the left, then click{' '}
                    <strong className="text-white">Run Threat Detection</strong> to inspect class probabilities and SHAP feature impacts.
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="aegis-glass rounded-2xl p-6 flex flex-wrap items-center justify-between gap-4">
            <label className="flex items-center gap-3 cursor-pointer flex-1 min-w-[260px]">
              <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center">
                <Upload size={18} className="text-[#4dd8e6]" />
              </div>
              <div>
                <p className="text-sm font-medium text-white">
                  {csvFile ? csvFile.name : 'Upload Network Traffic CSV for Detection'}
                </p>
                <p className="text-xs text-[#8cb2bf]">
                  Supports UNSW-NB15 and custom feature CSVs up to 5,000 rows per scan
                </p>
              </div>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
                className="hidden"
              />
            </label>
            <button
              onClick={runCsvDetection}
              disabled={runningCsv || !csvFile}
              className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-[#2ec4d6] to-[#1a8a9c] hover:brightness-110 disabled:opacity-50 text-[#031016] font-bold text-sm"
            >
              {runningCsv ? 'Scanning CSV...' : 'Scan CSV Records'}
            </button>
          </div>

          {csvResult ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="aegis-kpi-deep-teal rounded-2xl p-4">
                  <span className="text-xs text-[#b5d6e0]">Records Scanned</span>
                  <p className="text-2xl font-bold text-white">{csvResult.total_records.toLocaleString()}</p>
                </div>
                <div className="aegis-kpi-ocean rounded-2xl p-4">
                  <span className="text-xs text-[#b5d6e0]">Normal</span>
                  <p className="text-2xl font-bold text-emerald-300">{csvResult.normal_count.toLocaleString()}</p>
                </div>
                <div className="aegis-kpi-teal-sand rounded-2xl p-4">
                  <span className="text-xs text-[#e5ded4]">Attacks</span>
                  <p className="text-2xl font-bold text-red-300">{csvResult.attack_count.toLocaleString()}</p>
                </div>
                <div className="aegis-kpi-warm-sand rounded-2xl p-4">
                  <span className="text-xs text-[#f3e7d8]">Attack Rate</span>
                  <p className="text-2xl font-bold text-white">{csvResult.attack_rate_pct}%</p>
                </div>
              </div>

              {csvResult.representative_explanations[0]?.shap_waterfall_base64 && (
                <div className="aegis-glass rounded-2xl p-4">
                  <h3 className="text-sm font-semibold text-white mb-2">
                    Highest-Risk Record SHAP Explanation (Row {csvResult.representative_explanations[0].row_index})
                  </h3>
                  <img
                    src={csvResult.representative_explanations[0].shap_waterfall_base64}
                    alt="Representative SHAP"
                    className="w-full rounded-xl"
                  />
                </div>
              )}

              <div className="aegis-glass rounded-2xl p-4 overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-[#8cb2bf] border-b border-teal-400/15">
                      <th className="text-left py-2">Row</th>
                      <th className="text-left py-2">Predicted Class</th>
                      <th className="text-right py-2">Attack Prob</th>
                      <th className="text-right py-2">Risk</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-teal-400/10">
                    {csvResult.predictions.slice(0, 100).map((r) => (
                      <tr key={r.row_index}>
                        <td className="py-1.5 font-mono text-[#8cb2bf]">{r.row_index}</td>
                        <td className="py-1.5 text-white">{r.predicted_class}</td>
                        <td className="py-1.5 text-right font-mono text-[#4dd8e6]">
                          {(r.attack_probability * 100).toFixed(2)}%
                        </td>
                        <td className="py-1.5 text-right">
                          <RiskBadge risk={r.risk_level} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="aegis-glass rounded-2xl p-12 text-center text-[#8cb2bf] text-sm">
              Upload a CSV file above and click <strong className="text-white">Scan CSV Records</strong> to run batch detection, risk grading, and representative SHAP analysis.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

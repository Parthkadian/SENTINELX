import { useEffect, useState } from 'react';
import { Sparkles, ShieldCheck, AlertOctagon } from 'lucide-react';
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
import { aegisApi, type AegisAnalyzeResponse, type SavedReportSummary } from '@/api/aegis';
import { RiskBadge, buildSampleFlow } from '@/components/aegis/AegisShared';
import toast from 'react-hot-toast';

export default function ThreatIntelligencePage() {
  const [models, setModels] = useState<Array<{ model_id: string; model_type: string; feature_names: string[] }>>([]);
  const [selectedModelId, setSelectedModelId] = useState('');
  const [recordJson, setRecordJson] = useState('{}');
  const [includeLime, setIncludeLime] = useState(true);
  const [loading, setLoading] = useState(false);
  const [analysis, setAnalysis] = useState<AegisAnalyzeResponse | null>(null);
  const [savedHistory, setSavedHistory] = useState<SavedReportSummary[]>([]);

  const loadHistory = async () => {
    try {
      const res = await aegisApi.listReports('threat_analysis');
      setSavedHistory(res.reports);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    aegisApi.listModels().then((res) => {
      setModels(res.models);
      const chosen = res.active_model_id || res.models[0]?.model_id || '';
      setSelectedModelId(chosen);
      const meta = res.models.find((m) => m.model_id === chosen);
      setRecordJson(JSON.stringify(buildSampleFlow(meta?.feature_names ?? []), null, 2));
    });
    loadHistory();
  }, []);

  const runInvestigation = async () => {
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(recordJson);
    } catch {
      toast.error('Invalid JSON input.');
      return;
    }
    setLoading(true);
    try {
      const res = await aegisApi.analyzeRecord(parsed, selectedModelId || undefined, includeLime, 10);
      setAnalysis(res);
      loadHistory();
    } finally {
      setLoading(false);
    }
  };

  const openSavedReport = async (reportId: string) => {
    const doc = await aegisApi.getReport(reportId);
    setAnalysis(doc.data as unknown as AegisAnalyzeResponse);
  };

  const intel = analysis?.intelligence_report;
  const shapVals = analysis?.shap_explanation?.values ?? [];

  return (
    <div className="space-y-6 w-full animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm text-[#98bac6]">
          Combines ML threat classification, SHAP &amp; LIME attributions, and structured Groq LLaMA 3.1 SOC intelligence
        </p>

        <select
          value={selectedModelId}
          onChange={(e) => setSelectedModelId(e.target.value)}
          className="aegis-pill rounded-full px-3.5 py-2 text-xs text-white focus:outline-none"
        >
          {models.map((m) => (
            <option key={m.model_id} value={m.model_id} className="bg-[#071c26]">
              {m.model_id} ({m.model_type})
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Input + History */}
        <div className="space-y-4">
          <div className="aegis-glass rounded-2xl p-4 space-y-3">
            <h2 className="text-sm font-semibold text-white">Inspect Network Flow</h2>
            <textarea
              value={recordJson}
              onChange={(e) => setRecordJson(e.target.value)}
              rows={13}
              className="w-full bg-gray-950 border border-gray-800 rounded-lg p-3 font-mono text-xs text-gray-200"
            />
            <label className="flex items-center gap-2 text-xs text-gray-300">
              <input
                type="checkbox"
                checked={includeLime}
                onChange={(e) => setIncludeLime(e.target.checked)}
              />
              Include LIME local surrogate explanation
            </label>
            <button
              onClick={runInvestigation}
              disabled={loading || !selectedModelId}
              className="w-full py-2.5 rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white font-semibold text-sm"
            >
              {loading ? 'Investigating (/analyze)...' : 'Run Full Investigation'}
            </button>
          </div>

          <div className="rounded-xl bg-gray-900 border border-gray-800 p-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-gray-400">
              Saved Investigations ({savedHistory.length})
            </h3>
            <div className="max-h-56 overflow-y-auto space-y-1.5">
              {savedHistory.map((item) => (
                <button
                  key={item.report_id}
                  onClick={() => openSavedReport(item.report_id)}
                  className="w-full text-left bg-gray-950/60 hover:bg-gray-800 border border-gray-800 rounded px-3 py-2 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white">
                      {String(item.summary?.predicted_class ?? 'Unknown')}
                    </span>
                    <RiskBadge risk={String(item.summary?.risk_level ?? 'LOW')} />
                  </div>
                  <p className="text-gray-500 font-mono mt-0.5">{item.created_at.slice(0, 19)}</p>
                </button>
              ))}
              {savedHistory.length === 0 && (
                <p className="text-xs text-gray-500 py-3">No saved investigations yet.</p>
              )}
            </div>
          </div>
        </div>

        {/* Right: Structured 9-Section Report + Visuals */}
        <div className="lg:col-span-2 space-y-5">
          {analysis && intel ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                  <span className="text-xs text-gray-400">Detected Threat</span>
                  <p className="text-lg font-bold text-white">{intel.detected_threat}</p>
                </div>
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                  <span className="text-xs text-gray-400">Attack Probability</span>
                  <p className="text-lg font-bold text-cyan-400">
                    {(analysis.prediction.attack_probability * 100).toFixed(2)}%
                  </p>
                </div>
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                  <span className="text-xs text-gray-400 block mb-1">Risk Level</span>
                  <RiskBadge risk={intel.risk_level} />
                </div>
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-4">
                  <span className="text-xs text-gray-400">Narrative Engine</span>
                  <p className="text-xs font-semibold text-violet-300 mt-1">
                    {intel.source === 'groq_llm' ? `Groq (${intel.model_used})` : 'Deterministic Fallback'}
                  </p>
                </div>
              </div>

              <div className="aegis-glass rounded-2xl p-5 space-y-4 text-sm">
                <p className="text-xs text-amber-300/90 bg-amber-500/10 border border-amber-500/30 rounded px-3 py-2">
                  {intel.disclaimer}
                  {intel.fallback_reason ? ` (Fallback reason: ${intel.fallback_reason})` : ''}
                </p>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                    1. Executive Summary
                  </h3>
                  <p className="text-gray-200 mt-1 leading-relaxed">{intel.executive_summary}</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-gray-950/60 border border-gray-800 rounded-lg p-3.5">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                      5. Important Network Features
                    </h4>
                    <ul className="mt-2 space-y-1 text-xs text-gray-300 list-disc list-inside">
                      {intel.important_network_features.map((f, idx) => (
                        <li key={idx}>{f}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="bg-gray-950/60 border border-gray-800 rounded-lg p-3.5">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                      8. Recommended Mitigation Actions
                    </h4>
                    <ul className="mt-2 space-y-1 text-xs text-gray-300 list-disc list-inside">
                      {intel.recommended_mitigation_actions.map((m, idx) => (
                        <li key={idx}>{m}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                    6. SHAP-Based Explanation
                  </h4>
                  <p className="text-gray-300 text-xs mt-1 leading-relaxed">{intel.shap_based_explanation}</p>
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-red-400 flex items-center gap-1">
                    <AlertOctagon size={13} /> 7. Possible Security Impact
                  </h4>
                  <p className="text-gray-300 text-xs mt-1 leading-relaxed">{intel.possible_security_impact}</p>
                </div>

                <div className="bg-sky-500/10 border border-sky-500/30 rounded-lg p-3">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-sky-300 flex items-center gap-1">
                    <ShieldCheck size={13} /> 9. Analyst Investigation Notes
                  </h4>
                  <p className="text-sky-100 text-xs mt-1">{intel.analyst_investigation_notes}</p>
                </div>
              </div>

              {shapVals.length > 0 && (
                <div className="rounded-xl bg-gray-900 border border-gray-800 p-5">
                  <h3 className="text-sm font-semibold text-white mb-3">SHAP Feature Contribution Ranking</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={[...shapVals].reverse()} layout="vertical" margin={{ left: 30 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                        <XAxis type="number" stroke="#9ca3af" fontSize={11} />
                        <YAxis type="category" dataKey="feature" stroke="#d1d5db" fontSize={11} width={100} />
                        <Tooltip contentStyle={{ backgroundColor: '#111827', borderColor: '#374151' }} />
                        <Bar dataKey="shap_value">
                          {[...shapVals].reverse().map((v, i) => (
                            <Cell key={i} fill={v.shap_value >= 0 ? '#ef4444' : '#10b981'} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {analysis.shap_explanation?.summary_plot_base64 && (
                  <div className="rounded-xl bg-gray-900 border border-gray-800 p-3">
                    <img src={analysis.shap_explanation.summary_plot_base64} alt="SHAP Waterfall" className="w-full rounded" />
                  </div>
                )}
                {analysis.lime_explanation?.plot_base64 && (
                  <div className="rounded-xl bg-gray-900 border border-gray-800 p-3">
                    <img src={analysis.lime_explanation.plot_base64} alt="LIME Explanation" className="w-full rounded" />
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="rounded-xl bg-gray-900 border border-gray-800 p-12 text-center text-gray-500 text-sm">
              Run a threat investigation or select a saved investigation on the left to inspect the structured Groq LLaMA 3.1 report and SHAP/LIME evidence.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

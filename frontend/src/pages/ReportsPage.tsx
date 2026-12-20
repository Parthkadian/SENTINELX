import { useEffect, useState } from 'react';
import { Download, FileText, RefreshCw } from 'lucide-react';
import { aegisApi, type SavedReportSummary } from '@/api/aegis';

export default function ReportsPage() {
  const [reports, setReports] = useState<SavedReportSummary[]>([]);
  const [filter, setFilter] = useState<string>('');
  const [selectedId, setSelectedId] = useState<string>('');
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  const loadReports = async (rtype?: string) => {
    setLoading(true);
    try {
      const res = await aegisApi.listReports(rtype || undefined);
      setReports(res.reports);
      if (res.reports.length > 0) {
        const firstId = res.reports[0].report_id;
        setSelectedId(firstId);
        const doc = await aegisApi.getReport(firstId);
        setDetail(doc.data);
      } else {
        setSelectedId('');
        setDetail(null);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports(filter);
  }, [filter]);

  const selectReport = async (id: string) => {
    setSelectedId(id);
    const doc = await aegisApi.getReport(id);
    setDetail(doc.data);
  };

  return (
    <div className="space-y-6 w-full animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm text-[#98bac6]">
          Inspect persisted threat investigations, batch CSV scans, and analytics profiles — export as JSON, CSV, or PDF
        </p>

        <div className="flex items-center gap-3">
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="aegis-pill rounded-full px-3.5 py-2 text-xs text-white focus:outline-none"
          >
            <option value="" className="bg-[#071c26]">All Report Types</option>
            <option value="threat_analysis" className="bg-[#071c26]">Threat Analysis</option>
            <option value="batch_csv" className="bg-[#071c26]">Batch CSV</option>
            <option value="analytics_profile" className="bg-[#071c26]">Analytics Profile</option>
          </select>
          <button
            onClick={() => loadReports(filter)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full aegis-pill text-xs text-[#d6ecf2] hover:text-white"
          >
            <RefreshCw size={13} /> Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-gray-400">Loading saved reports...</p>
      ) : reports.length === 0 ? (
        <div className="rounded-xl bg-gray-900 border border-gray-800 p-10 text-center text-gray-500 text-sm">
          No reports found. Run an analysis in Threat Intelligence, Batch Analysis, or Analytics Hub to generate reports.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="rounded-xl bg-gray-900 border border-gray-800 p-4 space-y-2 max-h-[600px] overflow-y-auto">
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-2">
              Saved Reports ({reports.length})
            </p>
            {reports.map((r) => (
              <button
                key={r.report_id}
                onClick={() => selectReport(r.report_id)}
                className={`w-full text-left rounded-lg px-3 py-2.5 border text-xs transition-colors ${
                  selectedId === r.report_id
                    ? 'bg-cyan-500/15 border-cyan-500/50 text-white'
                    : 'bg-gray-950/60 border-gray-800 text-gray-300 hover:bg-gray-800'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold uppercase text-cyan-300">{r.report_type}</span>
                  <span className="font-mono text-gray-500">{r.report_id.slice(0, 8)}</span>
                </div>
                <p className="text-gray-400 mt-1">{r.created_at.slice(0, 19)}</p>
              </button>
            ))}
          </div>

          <div className="lg:col-span-2 aegis-glass rounded-2xl p-5 space-y-4">
            {selectedId && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-800 pb-3">
                  <div>
                    <h2 className="text-sm font-semibold text-white">Report {selectedId}</h2>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => aegisApi.downloadReportExport(selectedId, 'json')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 border border-gray-700 text-xs text-gray-200"
                    >
                      <Download size={13} /> JSON
                    </button>
                    <button
                      onClick={() => aegisApi.downloadReportExport(selectedId, 'csv')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-gray-800 hover:bg-gray-700 border border-gray-700 text-xs text-gray-200"
                    >
                      <Download size={13} /> CSV
                    </button>
                    <button
                      onClick={() => aegisApi.downloadReportExport(selectedId, 'pdf')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-cyan-500 hover:bg-cyan-400 text-gray-950 font-semibold text-xs"
                    >
                      <Download size={13} /> PDF
                    </button>
                  </div>
                </div>

                <pre className="bg-gray-950 border border-gray-800 rounded-lg p-4 text-xs font-mono text-gray-300 overflow-auto max-h-[500px]">
                  {JSON.stringify(detail, null, 2)}
                </pre>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

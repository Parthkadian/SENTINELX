import axios from 'axios';
import toast from 'react-hot-toast';

const AEGIS_BASE = import.meta.env.VITE_API_URL
  ? `${import.meta.env.VITE_API_URL}/api/sentinelx`
  : '/api/sentinelx';

const V1_BASE = import.meta.env.VITE_API_URL
  ? `${import.meta.env.VITE_API_URL}/api/v1`
  : '/api/v1';

const aegisHttp = axios.create({
  baseURL: AEGIS_BASE,
  timeout: 180_000,
});

aegisHttp.interceptors.response.use(
  (res) => res,
  (err) => {
    const rawDetail = err?.response?.data?.detail;
    const msg =
      typeof rawDetail === 'object' && rawDetail !== null
        ? rawDetail.message || JSON.stringify(rawDetail)
        : rawDetail || err.message || 'SENTINELX API error';
    if (!err?.config?._silent) {
      toast.error(String(msg), { duration: 5000 });
    }
    return Promise.reject(new Error(String(msg)));
  },
);

export type RiskLevel = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';

export interface AegisRootInfo {
  application_name: string;
  version: string;
  api_status: string;
  available_services: string[];
  active_model_id: string | null;
  groq_configured: boolean;
  database_backend?: string;
  database_connected?: boolean;
}

export interface AegisSinglePrediction {
  predicted_class: string;
  attack_probability: number;
  confidence: number;
  risk_level: RiskLevel;
  class_probabilities: Record<string, number>;
  model_identifier: string;
  prediction_timestamp: string;
}

export interface AegisPredictResponse extends AegisSinglePrediction {
  predictions: AegisSinglePrediction[];
}

export interface ShapFeatureContribution {
  feature: string;
  value: number;
  shap_value: number;
  pct_contribution: number;
  direction: string;
}

export interface ThreatIntelligenceReport {
  executive_summary: string;
  detected_threat: string;
  risk_level: RiskLevel;
  prediction_confidence: string;
  important_network_features: string[];
  shap_based_explanation: string;
  possible_security_impact: string;
  recommended_mitigation_actions: string[];
  analyst_investigation_notes: string;
  source: 'groq_llm' | 'deterministic_fallback';
  model_used: string;
  disclaimer: string;
  fallback_reason?: string | null;
}

export interface BusinessIntelligenceReport {
  executive_overview: string;
  dataset_health: string;
  dominant_attack_categories: string[];
  important_trends: string[];
  unusual_observations: string[];
  outlier_findings: string;
  potential_security_implications: string;
  recommended_analyst_actions: string[];
  source: 'groq_llm' | 'deterministic_fallback';
  model_used: string;
  disclaimer: string;
  fallback_reason?: string | null;
}

export interface AegisAnalyzeResponse {
  analysis_id: string;
  timestamp: string;
  model_identifier: string;
  model_type: string;
  prediction: AegisSinglePrediction;
  input_features: Record<string, unknown>;
  shap_explanation: {
    values?: ShapFeatureContribution[];
    force_plot_base64?: string;
    summary_plot_base64?: string;
    expected_value?: number;
    prediction_label?: string;
    prediction_probability?: number;
    class_probabilities?: Record<string, number>;
  };
  lime_explanation?: {
    explanation?: Array<{ feature_condition: string; weight: number }>;
    feature_details?: Array<{
      condition: string;
      feature_name: string;
      actual_value: number | null;
      weight: number;
      direction: string;
    }>;
    plot_base64?: string;
    local_fidelity?: number;
    fidelity_score?: number;
  } | null;
  intelligence_report: ThreatIntelligenceReport;
  report_path?: string | null;
}

export interface BatchCsvPredictionRow {
  row_index: number;
  predicted_class: string;
  attack_probability: number;
  confidence: number;
  risk_level: RiskLevel;
  true_label?: string | null;
}

export interface AegisAnalyzeCsvResponse {
  analysis_id: string;
  timestamp: string;
  filename: string;
  model_identifier: string;
  model_type: string;
  total_records: number;
  normal_count: number;
  attack_count: number;
  attack_rate_pct: number;
  risk_distribution: Record<string, number>;
  attack_category_distribution: Record<string, number>;
  evaluation_metrics?: {
    accuracy: number;
    precision: number;
    recall: number;
    f1_score: number;
    evaluated_rows: number;
  } | null;
  representative_explanations: Array<{
    row_index: number;
    predicted_class: string;
    attack_probability: number;
    risk_level: RiskLevel;
    top_shap_features: ShapFeatureContribution[];
    shap_waterfall_base64?: string | null;
  }>;
  predictions: BatchCsvPredictionRow[];
  intelligence_report: BusinessIntelligenceReport;
  report_path?: string | null;
}

export interface BatchProfileResponse {
  generated_at: string;
  dataset_name?: string;
  report_id?: string;
  profile: {
    row_count: number;
    column_count: number;
    dtypes: Record<string, string>;
    total_missing_values: number;
    missing_values: Record<string, { missing_count: number; missing_pct: number }>;
    duplicate_rows: number;
    duplicate_pct: number;
    numeric_feature_count: number;
    categorical_feature_count: number;
    numerical_statistics: Array<{
      feature: string;
      count: number;
      mean: number | null;
      std: number | null;
      min: number | null;
      q25: number | null;
      median: number | null;
      q75: number | null;
      max: number | null;
      skewness: number | null;
    }>;
    categorical_distributions: Record<string, { unique_count: number; top_values: Record<string, number> }>;
    class_distribution: Record<string, number>;
    attack_category_distribution: Record<string, number>;
  };
  trends: {
    total_records: number;
    normal_count: number;
    attack_count: number;
    attack_percentage: number;
    attack_category_distribution: Record<string, number>;
    feature_trends: Array<{
      feature: string;
      normal_mean: number;
      attack_mean: number;
      normal_median: number;
      attack_median: number;
      relative_shift_pct: number;
      abs_diff: number;
    }>;
  };
  correlation: {
    features: string[];
    matrix: number[][];
    strong_correlations: Array<{
      feature_a: string;
      feature_b: string;
      correlation: number;
      abs_correlation: number;
      direction: string;
    }>;
    threshold: number;
  };
  outliers: {
    iqr_multiplier: number;
    features_analyzed: number;
    features_with_outliers: number;
    total_outlier_cells: number;
    features: Array<{
      feature: string;
      q1: number;
      q3: number;
      iqr: number;
      lower_bound: number;
      upper_bound: number;
      outlier_count: number;
      outlier_pct: number;
      sample_count: number;
    }>;
    top_outlier_features: Array<{
      feature: string;
      q1: number;
      q3: number;
      iqr: number;
      lower_bound: number;
      upper_bound: number;
      outlier_count: number;
      outlier_pct: number;
    }>;
  };
  business_intelligence?: BusinessIntelligenceReport | null;
}

export interface SocOverviewResponse {
  total_analyzed_traffic: number;
  normal_traffic_count: number;
  detected_attacks: number;
  critical_high_events: number;
  attack_distribution: Record<string, number>;
  recent_threat_activity: Array<{
    timestamp: string;
    type: string;
    target: string;
    attacks: number;
    total: number;
    risk: string;
    report_id: string;
  }>;
  total_saved_reports: number;
  total_models: number;
  active_model: {
    model_id: string;
    model_type: string;
    mode?: string;
    dataset_filename?: string;
    accuracy?: number;
    f1_score?: number;
    precision?: number;
    recall?: number;
    roc_auc?: number;
    false_positive_rate?: number;
    is_loaded?: boolean;
    is_active?: boolean;
  } | null;
  models_summary: Array<{
    model_id: string;
    model_type: string;
    accuracy?: number;
    f1_score?: number;
    is_active?: boolean;
  }>;
}

export interface TrackingExperimentsResponse {
  mlflow: {
    experiment_id?: string;
    experiment_name: string;
    tracking_uri: string;
    runs: Array<{
      mlflow_run_id: string;
      run_name: string;
      status: string;
      start_time: number;
      artifact_uri: string;
      artifacts: string[];
      tags: Record<string, string>;
      params: Record<string, string>;
      metrics: Record<string, number>;
    }>;
    error?: string;
  };
  mlflow_info: {
    experiment_name: string;
    tracking_uri: string;
  };
  json_experiments: Array<Record<string, unknown>>;
  postgres_experiments: Array<Record<string, unknown>>;
}

export interface SavedReportSummary {
  report_id: string;
  report_type: string;
  created_at: string;
  filename: string;
  summary: Record<string, unknown>;
}

export const aegisApi = {
  getRoot: async (): Promise<AegisRootInfo> => {
    const res = await aegisHttp.get<AegisRootInfo>('/');
    return res.data;
  },

  getSocOverview: async (): Promise<SocOverviewResponse> => {
    const res = await aegisHttp.get<SocOverviewResponse>('/soc/overview');
    return res.data;
  },

  listModels: async () => {
    const res = await aegisHttp.get<{
      models: Array<{
        model_id: string;
        model_type: string;
        created_at: string;
        dataset_filename?: string;
        mode?: string;
        accuracy?: number;
        f1_score?: number;
        precision?: number;
        recall?: number;
        roc_auc?: number;
        false_positive_rate?: number;
        feature_names: string[];
        is_loaded: boolean;
        is_active?: boolean;
      }>;
      active_model_id?: string | null;
      total: number;
    }>('/models');
    return res.data;
  },

  activateModel: async (modelId: string) => {
    const res = await axios.post(`${V1_BASE}/models/${modelId}/activate`);
    return res.data;
  },

  predictRecord: async (record: Record<string, unknown>, modelId?: string): Promise<AegisPredictResponse> => {
    const res = await aegisHttp.post<AegisPredictResponse>('/predict', {
      record,
      model_id: modelId || null,
    });
    return res.data;
  },

  analyzeRecord: async (
    record: Record<string, unknown>,
    modelId?: string,
    includeLime = true,
    maxDisplayFeatures = 10,
  ): Promise<AegisAnalyzeResponse> => {
    const res = await aegisHttp.post<AegisAnalyzeResponse>('/analyze', {
      record,
      model_id: modelId || null,
      include_lime: includeLime,
      max_display_features: maxDisplayFeatures,
    });
    return res.data;
  },

  analyzeCsv: async (
    file: File,
    modelId?: string,
    maxRows = 5000,
  ): Promise<AegisAnalyzeCsvResponse> => {
    const form = new FormData();
    form.append('file', file);
    if (modelId) form.append('model_id', modelId);
    form.append('max_rows', String(maxRows));
    const res = await aegisHttp.post<AegisAnalyzeCsvResponse>('/analyze-csv', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  batchProfileFile: async (
    file: File,
    options?: { targetColumn?: string; includeAiSummary?: boolean; iqrMultiplier?: number },
  ): Promise<BatchProfileResponse> => {
    const form = new FormData();
    form.append('file', file);
    if (options?.targetColumn) form.append('target_column', options.targetColumn);
    form.append('include_ai_summary', String(options?.includeAiSummary ?? true));
    form.append('iqr_multiplier', String(options?.iqrMultiplier ?? 1.5));
    const res = await aegisHttp.post<BatchProfileResponse>('/analytics/batch-profile', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  batchProfileDataset: async (
    datasetId: string,
    options?: { targetColumn?: string; includeAiSummary?: boolean; iqrMultiplier?: number },
  ): Promise<BatchProfileResponse> => {
    const res = await aegisHttp.post<BatchProfileResponse>('/analytics/batch-profile', {
      dataset_id: datasetId,
      target_column: options?.targetColumn || null,
      include_ai_summary: options?.includeAiSummary ?? true,
      iqr_multiplier: options?.iqrMultiplier ?? 1.5,
    });
    return res.data;
  },

  getTrackingExperiments: async (): Promise<TrackingExperimentsResponse> => {
    const res = await aegisHttp.get<TrackingExperimentsResponse>('/tracking/experiments');
    return res.data;
  },

  listReports: async (reportType?: string): Promise<{ reports: SavedReportSummary[]; total: number }> => {
    const res = await aegisHttp.get<{ reports: SavedReportSummary[]; total: number }>('/reports', {
      params: reportType ? { report_type: reportType } : undefined,
    });
    return res.data;
  },

  getReport: async (reportId: string): Promise<{ report_id: string; report_type: string; created_at: string; data: Record<string, unknown> }> => {
    const res = await aegisHttp.get(`/reports/${reportId}`);
    return res.data;
  },

  downloadReportExport: async (reportId: string, format: 'json' | 'csv' | 'pdf'): Promise<void> => {
    const res = await aegisHttp.get(`/reports/${reportId}/export`, {
      params: { format },
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `sentinelx_report_${reportId.slice(0, 8)}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
};

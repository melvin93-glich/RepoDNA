export interface CommitSummary {
  sha: string;
  short_sha: string;
  subject: string;
  author_name: string;
  authored_at: string;
  parent_count: number;
}

export interface CommitsResponse {
  items: CommitSummary[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
  analyzed_commit_sha: string | null;
}

export interface FileChange {
  path: string;
  status: 'added' | 'modified' | 'deleted';
  category: 'ignored' | 'test' | 'source' | 'config' | 'docs' | 'other';
  language: string;
  additions: number;
  deletions: number;
  is_binary: boolean;
}

export interface ComparisonSummary {
  files_changed: number;
  added: number;
  modified: number;
  deleted: number;
  additions: number;
  deletions: number;
  binary_files: number;
  by_category: Record<string, number>;
}

export interface ComparisonResponse {
  base: CommitSummary;
  target: CommitSummary;
  relationship: 'identical' | 'base_is_ancestor' | 'target_is_ancestor' | 'diverged';
  summary: ComparisonSummary;
  files: FileChange[];
  truncated: boolean;
  warnings: string[];
  notes: string[];
}

export interface GraphBasisInfo {
  sha: string;
  source: 'stored_analysis' | 'snapshot';
}

export interface AffectedFile {
  path: string;
  language: string;
  impact_level: 'direct' | 'indirect';
  distance: number;
  reached_from: string[];
  path_chain: string[];
  import_evidence: Array<{ changed_file: string; import_lines: number[] }>;
  imports_deleted_file: boolean;
  deleted_files: string[];
  is_test_file: boolean;
  in_cycle: boolean;
  dependents_count: number;
  pagerank_percentile: number;
  reason: string;
}

export interface Notice {
  code: string;
  severity: 'info' | 'warning';
  message: string;
  paths?: string[] | null;
}

export interface ImpactSection {
  status: 'ok' | 'unavailable' | 'not_applicable';
  reason?: string | null;
  graph_basis?: { target?: GraphBasisInfo | null; base?: GraphBasisInfo | null } | null;
  max_depth: number;
  counts: {
    changed_analyzed: number;
    direct: number;
    indirect: number;
    truncated: boolean;
  };
  direct: AffectedFile[];
  indirect: AffectedFile[];
  notices: Notice[];
}

export interface ChangedFunction {
  path: string;
  qualified_name: string;
  start_line: number;
  end_line: number;
  cyclomatic_complexity: number;
  max_nesting_depth: number;
}

export interface RiskFactor {
  id: string;
  label: string;
  weight: number;
  available: boolean;
  raw_value?: number | null;
  raw_unit?: string | null;
  normalized?: number | null;
  points?: number | null;
  explanation: string;
  kind: 'measured_input';
}

export interface RiskAssessment {
  status: 'ok' | 'not_applicable';
  reason?: string | null;
  score?: number | null;
  category?: 'Low' | 'Medium' | 'High' | null;
  thresholds: { medium_from: number; high_from: number };
  data_completeness: number;
  factors: RiskFactor[];
  formula_text: string;
  disclaimer: string;
  limitations: string[];
}

export interface TestTarget {
  path: string;
  kind:
    | 'existing_test_to_run'
    | 'changed_source_without_detected_test'
    | 'high_importance_affected_file';
  reason: string;
  related_changed_files: string[];
}

export interface ImpactResponse {
  comparison: ComparisonResponse;
  impact: ImpactSection;
  changed_functions: {
    status: 'ok' | 'unavailable' | 'not_applicable';
    reason?: string | null;
    items: ChangedFunction[];
  };
  risk: RiskAssessment;
  test_guidance: {
    status: 'ok' | 'unavailable' | 'not_applicable';
    test_files_detected: number;
    detection_method: string;
    targets: TestTarget[];
    disclaimer: string;
  };
  labels: {
    measured: string[];
    estimated: string[];
  };
  warnings: string[];
  timings_ms: Record<string, number>;
}

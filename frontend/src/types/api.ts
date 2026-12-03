export interface MetricsTotals {
  total_files: number;
  recognized_files: number;
  source_files: number;
  binary_files: number;
  unknown_files: number;
  total_lines: number;
  blank_lines: number;
  comment_lines: number;
  code_lines: number;
  total_size_bytes: number;
  comment_ratio: number;
}

export interface AnalyzeResponse {
  repository_id: string;
  status: string;
  owner: string;
  repo: string;
  url: string;
  analyzed_at: string;
  summary: MetricsTotals;
  warnings: string[];
}

export interface LanguageBreakdownItem {
  language: string;
  category: string;
  files: number;
  total_lines: number;
  code_lines: number;
  blank_lines: number;
  comment_lines: number;
  size_bytes: number;
  share_percent: number;
}

export interface ChurnMetrics {
  total_additions: number;
  total_deletions: number;
  total_changes: number;
  recent_changes: number;
  churn_per_commit: number;
}

export interface FileRankItem {
  path: string;
  value: number;
}

export interface Rankings {
  largest_source_files: FileRankItem[];
  most_changed_files: FileRankItem[] | null;
  most_committed_files: FileRankItem[] | null;
  most_authors_files: FileRankItem[] | null;
}

export interface MetricsResponse {
  totals: MetricsTotals;
  language_breakdown: LanguageBreakdownItem[];
  churn: ChurnMetrics | null;
  rankings: Rankings;
  definitions: Record<string, string>;
}

export interface ContributorStat {
  email: string;
  commits: number;
}

export interface HeuristicIndicators {
  keyword_counts: Record<string, number>;
  indicator_commit_count: number;
}

export interface FileHistory {
  path: string;
  commit_count: number;
  author_count: number;
  first_modified: string;
  last_modified: string;
  last_commit_hash: string;
  additions: number;
  deletions: number;
  total_changes: number;
  recent_changes: number;
  change_frequency: number;
  heuristic_fix_commits: number;
}

export interface HistoryResponse {
  history_available: boolean;
  total_commits: number;
  commits_analyzed: number;
  truncated: boolean;
  total_contributors: number;
  first_commit_date: string | null;
  latest_commit_date: string | null;
  age_days: number | null;
  active_span_days: number | null;
  top_contributors: ContributorStat[];
  heuristic_indicators: HeuristicIndicators;
  notes: string;
  total_files: number;
  limit: number;
  offset: number;
  files: FileHistory[];
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
  };
}

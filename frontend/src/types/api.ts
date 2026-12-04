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
  code_analysis_status: string;
  dependency_status: string;
  total_functions: number;
  total_classes: number;
  internal_dependency_edges: number;
}

export interface RepositoryDetailResponse {
  repository_id: string;
  owner: string;
  repo: string;
  url: string;
  analyzed_at: string;
  summary: MetricsTotals;
  warnings: string[];
  history_available: boolean;
  code_analysis_status: string;
  dependency_status: string;
  total_functions: number;
  total_classes: number;
  internal_dependency_edges: number;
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

export type ParseStatus =
  | 'ok'
  | 'partial_syntax_errors'
  | 'unsupported_language'
  | 'skipped_generated'
  | 'skipped_too_large'
  | 'skipped_limit'
  | 'read_error'
  | 'failed';

export interface ParameterInfo {
  name: string;
  annotation: string | null;
  has_default: boolean;
}

export interface FunctionMetrics {
  name: string;
  qualified_name: string;
  kind: 'function' | 'method' | 'constructor' | 'arrow_function' | 'function_expression';
  start_line: number;
  end_line: number;
  length_lines: number;
  parameters: ParameterInfo[];
  parameter_count: number;
  cyclomatic_complexity: number;
  branch_count: number;
  loop_count: number;
  max_nesting_depth: number;
  parent_class: string | null;
}

export interface ClassMetrics {
  name: string;
  kind: 'class' | 'interface' | 'enum' | 'record';
  bases: string[];
  interfaces: string[];
  start_line: number;
  end_line: number;
  methods: string[];
  method_count: number;
}

export interface AnnotatedImportStatement {
  module: string;
  kind: 'import' | 'from_import' | 'require' | 'dynamic_import' | 'export_from' | 'static_import';
  imported_names: string[];
  alias: string | null;
  line: number;
  is_relative: boolean;
  relative_level: number;
  is_type_only: boolean;
  is_wildcard: boolean;
  classification: 'internal' | 'external' | 'unresolved';
  target_path: string | null;
  package: string | null;
  external_category: 'stdlib' | 'third_party' | null;
}

export interface FileCodeSummary {
  path: string;
  language: string;
  parse_status: ParseStatus;
  parse_message: string | null;
  function_count: number;
  class_count: number;
  import_count: number;
  max_cyclomatic_complexity: number;
  avg_cyclomatic_complexity: number | null;
  max_nesting_depth: number;
}

export interface FunctionRankItem {
  path: string;
  qualified_name: string;
  start_line: number;
  value: number;
}

export interface LanguageCodeStats {
  language: string;
  files_supported: number;
  files_parsed: number;
  files_failed: number;
  functions: number;
  classes: number;
  imports: number;
}

export interface CodeAnalysisSummary {
  total_files: number;
  supported_files: number;
  parsed_files: number;
  failed_files: number;
  total_functions: number;
  total_classes: number;
  total_imports: number;
  avg_cyclomatic_complexity: number | null;
  max_cyclomatic_complexity: number;
  files_by_parse_status: Record<string, number>;
  by_language: LanguageCodeStats[];
  top_complex_functions: FunctionRankItem[];
  top_longest_functions: FunctionRankItem[];
  top_deepest_functions: FunctionRankItem[];
  warnings: string[];
  methodology: Record<string, string>;
}

export interface CodeAnalysisResponse {
  status: string;
  summary: CodeAnalysisSummary;
  total: number;
  limit: number;
  offset: number;
  items: FileCodeSummary[];
}

export interface FileCodeAnalysisResponse {
  path: string;
  language: string;
  parse_status: ParseStatus;
  parse_message: string | null;
  functions: FunctionMetrics[];
  classes: ClassMetrics[];
  imports: AnnotatedImportStatement[];
  function_count: number;
  class_count: number;
  import_count: number;
  max_cyclomatic_complexity: number;
  avg_cyclomatic_complexity: number | null;
  max_nesting_depth: number;
  methodology: Record<string, string>;
}

export interface DependencyNode {
  id: string;
  label: string;
  directory: string;
  language: string;
  dependency_count: number;
  dependent_count: number;
  degree_centrality: number;
  pagerank: number;
}

export interface CircularDependencyGroup {
  size: number;
  files: string[];
}

export interface ExternalPackageStat {
  package: string;
  category: 'stdlib' | 'third_party' | null;
  importing_file_count: number;
  import_count: number;
}

export interface DependencyRankItem {
  path: string;
  language: string;
  value: number;
}

export interface DependencySummary {
  node_count: number;
  edge_count: number;
  isolated_file_count: number;
  weakly_connected_components: number;
  density: number;
  circular_dependency_group_count: number;
  circular_dependency_groups: CircularDependencyGroup[];
  total_internal_imports: number;
  total_external_imports: number;
  total_unresolved_imports: number;
  top_external_packages: ExternalPackageStat[];
  most_dependents: DependencyRankItem[];
  most_dependencies: DependencyRankItem[];
  highest_degree_centrality: DependencyRankItem[];
  highest_pagerank: DependencyRankItem[];
  warnings: string[];
  definitions: Record<string, string>;
}

export interface DependencyGraphResponse {
  nodes: DependencyNode[];
  edges: Array<{ source: string; target: string; import_count: number }>;
  total_nodes: number;
  shown_nodes: number;
  total_edges: number;
  shown_edges: number;
  truncated: boolean;
  truncation_note: string | null;
}

export interface FileDependencyItem {
  path: string;
  language: string;
  import_count: number;
  import_lines: number[];
}

export interface FileDependenciesResponse {
  path: string;
  node: DependencyNode | null;
  items: FileDependencyItem[];
  external_imports: Array<{
    package: string;
    category: 'stdlib' | 'third_party' | null;
    import_count: number;
  }>;
  unresolved_imports: Array<{ module: string; kind: string; line: number }>;
  note: string | null;
}

export interface FileDependentsResponse {
  path: string;
  node: DependencyNode | null;
  items: FileDependencyItem[];
  note: string | null;
}

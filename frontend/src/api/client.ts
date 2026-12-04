import type {
  AnalyzeResponse,
  ApiErrorEnvelope,
  CodeAnalysisResponse,
  DependencyGraphResponse,
  DependencySummary,
  FileCodeAnalysisResponse,
  FileDependenciesResponse,
  FileDependentsResponse,
  HistoryResponse,
  MetricsResponse,
  RepositoryDetailResponse,
} from '../types/api';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://localhost:8000';

export class ApiClientError extends Error {
  code: string;

  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiClientError('NETWORK_ERROR', 'Cannot reach the RepoDNA API');
  }

  if (!response.ok) {
    try {
      const data = (await response.json()) as Partial<ApiErrorEnvelope>;
      if (data.error?.message) {
        throw new ApiClientError(data.error.code || 'API_ERROR', data.error.message);
      }
    } catch (err) {
      if (err instanceof ApiClientError) throw err;
    }
    throw new ApiClientError('API_ERROR', `Request failed with status ${response.status}`);
  }

  return (await response.json()) as T;
}

export function analyzeRepository(url: string): Promise<AnalyzeResponse> {
  return requestJson<AnalyzeResponse>('/api/repositories/analyze', {
    method: 'POST',
    body: JSON.stringify({ url }),
  });
}

export function fetchMetrics(repositoryId: string): Promise<MetricsResponse> {
  return requestJson<MetricsResponse>(`/api/repositories/${repositoryId}/metrics`);
}

export function fetchHistory(repositoryId: string): Promise<HistoryResponse> {
  return requestJson<HistoryResponse>(
    `/api/repositories/${repositoryId}/history?limit=10&sort_by=total_changes&order=desc`
  );
}

export function fetchRepositoryDetail(repositoryId: string): Promise<RepositoryDetailResponse> {
  return requestJson<RepositoryDetailResponse>(`/api/repositories/${repositoryId}`);
}

export function fetchCodeAnalysis(
  repositoryId: string,
  limit = 500,
  offset = 0
): Promise<CodeAnalysisResponse> {
  return requestJson<CodeAnalysisResponse>(
    `/api/repositories/${repositoryId}/code?limit=${limit}&offset=${offset}`
  );
}

export function fetchFileCodeAnalysis(
  repositoryId: string,
  path: string
): Promise<FileCodeAnalysisResponse> {
  return requestJson<FileCodeAnalysisResponse>(
    `/api/repositories/${repositoryId}/code/file?path=${encodeURIComponent(path)}`
  );
}

export function fetchDependenciesSummary(repositoryId: string): Promise<DependencySummary> {
  return requestJson<DependencySummary>(
    `/api/repositories/${repositoryId}/dependencies/summary`
  );
}

export function fetchDependenciesGraph(
  repositoryId: string,
  params: { includeIsolated?: boolean; focus?: string | null } = {}
): Promise<DependencyGraphResponse> {
  const qs = new URLSearchParams();
  if (params.includeIsolated) qs.set('include_isolated', 'true');
  if (params.focus) qs.set('focus', params.focus);
  const query = qs.toString();
  return requestJson<DependencyGraphResponse>(
    `/api/repositories/${repositoryId}/dependencies/graph${query ? `?${query}` : ''}`
  );
}

export function fetchFileDependencies(
  repositoryId: string,
  path: string
): Promise<FileDependenciesResponse> {
  return requestJson<FileDependenciesResponse>(
    `/api/repositories/${repositoryId}/dependencies/file/dependencies?path=${encodeURIComponent(path)}`
  );
}

export function fetchFileDependents(
  repositoryId: string,
  path: string
): Promise<FileDependentsResponse> {
  return requestJson<FileDependentsResponse>(
    `/api/repositories/${repositoryId}/dependencies/file/dependents?path=${encodeURIComponent(path)}`
  );
}

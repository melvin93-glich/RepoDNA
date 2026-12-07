import { ApiClientError } from './client';
import type { ApiErrorEnvelope } from '../types/api';
import type { CommitsResponse, ComparisonResponse, ImpactResponse } from '../types/impact';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://localhost:8000';

async function requestImpactJson<T>(path: string, init?: RequestInit): Promise<T> {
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

export function fetchCommits(
  repositoryId: string,
  limit = 50,
  offset = 0,
  q?: string
): Promise<CommitsResponse> {
  const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (q && q.trim()) qs.set('q', q.trim());
  return requestImpactJson<CommitsResponse>(
    `/api/repositories/${repositoryId}/commits?${qs.toString()}`
  );
}

export function compareCommitsApi(
  repositoryId: string,
  base: string,
  target: string
): Promise<ComparisonResponse> {
  return requestImpactJson<ComparisonResponse>(
    `/api/repositories/${repositoryId}/compare`,
    {
      method: 'POST',
      body: JSON.stringify({ base, target }),
    }
  );
}

export function analyzeImpactApi(
  repositoryId: string,
  base: string,
  target: string,
  maxDepth = 3
): Promise<ImpactResponse> {
  return requestImpactJson<ImpactResponse>(
    `/api/repositories/${repositoryId}/impact`,
    {
      method: 'POST',
      body: JSON.stringify({ base, target, max_depth: maxDepth }),
    }
  );
}

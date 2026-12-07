import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ApiClientError,
  fetchCodeAnalysis,
  fetchDependenciesSummary,
  fetchHistory,
  fetchMetrics,
  fetchRepositoryDetail,
} from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { ExpiredAnalysisNotice } from '../components/ExpiredAnalysisNotice';
import { LoadingState } from '../components/LoadingState';
import { RepoTabBar } from '../components/RepoTabBar';
import { ResultView } from '../components/ResultView';
import type {
  AnalyzeResponse,
  CodeAnalysisResponse,
  DependencySummary,
  HistoryResponse,
  MetricsResponse,
} from '../types/api';

export function OverviewPage() {
  const { repositoryId } = useParams<{ repositoryId: string }>();
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
  const [codeData, setCodeData] = useState<CodeAnalysisResponse | null>(null);
  const [depSummary, setDepSummary] = useState<DependencySummary | null>(null);

  useEffect(() => {
    if (!repositoryId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setNotFound(false);

    Promise.all([
      fetchRepositoryDetail(repositoryId),
      fetchMetrics(repositoryId),
      fetchHistory(repositoryId),
      fetchCodeAnalysis(repositoryId, 1, 0).catch(() => null),
      fetchDependenciesSummary(repositoryId).catch(() => null),
    ])
      .then(([detail, m, h, c, d]) => {
        if (cancelled) return;
        setAnalysis({ ...detail, status: 'completed' });
        setMetrics(m);
        setHistory(h);
        setCodeData(c);
        setDepSummary(d);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.code === 'REPOSITORY_NOT_FOUND') {
          setNotFound(true);
        } else if (err instanceof ApiClientError) {
          setError(err.message);
        } else {
          setError('Failed to load repository overview.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [repositoryId]);

  if (!repositoryId) return null;

  const topComplex = codeData?.summary.top_complex_functions[0];
  const topDependent = depSummary?.most_dependents[0];

  return (
    <div>
      <RepoTabBar repositoryId={repositoryId} />
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-8">
        {loading && <LoadingState />}
        {notFound && <ExpiredAnalysisNotice />}
        {error && <ErrorBanner message={error} />}
        {analysis && metrics && history && (
          <>
            {/* Day 2 & Day 3 Summary Cards */}
            <div className="grid gap-4 md:grid-cols-3">
              <section className="rounded-lg border border-slate-200 bg-white p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">Code Analysis</h3>
                    <p className="mt-1 text-xs text-slate-600">
                      Inspect functions, classes, nesting, and McCabe-style cyclomatic complexity.
                    </p>
                  </div>
                  <Link
                    to={`/repo/${repositoryId}/code`}
                    className="shrink-0 text-xs font-medium text-slate-900 underline hover:text-slate-600"
                  >
                    Explore code →
                  </Link>
                </div>
                {codeData ? (
                  <div className="mt-4 grid grid-cols-3 gap-3 text-xs">
                    <div className="rounded bg-slate-50 p-2.5">
                      <p className="text-slate-500">Functions</p>
                      <p className="text-base font-semibold text-slate-900">
                        {codeData.summary.total_functions.toLocaleString()}
                      </p>
                    </div>
                    <div className="rounded bg-slate-50 p-2.5">
                      <p className="text-slate-500">Classes</p>
                      <p className="text-base font-semibold text-slate-900">
                        {codeData.summary.total_classes.toLocaleString()}
                      </p>
                    </div>
                    <div className="rounded bg-slate-50 p-2.5">
                      <p className="text-slate-500">Parsed Files</p>
                      <p className="text-base font-semibold text-slate-900">
                        {codeData.summary.parsed_files.toLocaleString()}
                      </p>
                    </div>
                    {topComplex && (
                      <p className="col-span-3 text-slate-600">
                        Most complex:{' '}
                        <span className="font-mono text-slate-900">
                          {topComplex.qualified_name}
                        </span>{' '}
                        (complexity {topComplex.value})
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-amber-700">
                    Code analysis status: {analysis.code_analysis_status}
                  </p>
                )}
              </section>

              <section className="rounded-lg border border-slate-200 bg-white p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">Dependencies</h3>
                    <p className="mt-1 text-xs text-slate-600">
                      Explore internal file imports, PageRank centrality, and circular groups.
                    </p>
                  </div>
                  <Link
                    to={`/repo/${repositoryId}/dependencies`}
                    className="shrink-0 text-xs font-medium text-slate-900 underline hover:text-slate-600"
                  >
                    Explore dependencies →
                  </Link>
                </div>
                {depSummary ? (
                  <div className="mt-4 grid grid-cols-3 gap-3 text-xs">
                    <div className="rounded bg-slate-50 p-2.5">
                      <p className="text-slate-500">Internal Edges</p>
                      <p className="text-base font-semibold text-slate-900">
                        {depSummary.edge_count.toLocaleString()}
                      </p>
                    </div>
                    <div className="rounded bg-slate-50 p-2.5">
                      <p className="text-slate-500">Circular Groups</p>
                      <p className="text-base font-semibold text-slate-900">
                        {depSummary.circular_dependency_group_count.toLocaleString()}
                      </p>
                    </div>
                    <div className="rounded bg-slate-50 p-2.5">
                      <p className="text-slate-500">External Imps</p>
                      <p className="text-base font-semibold text-slate-900">
                        {depSummary.total_external_imports.toLocaleString()}
                      </p>
                    </div>
                    {topDependent && topDependent.value > 0 && (
                      <p className="col-span-3 text-slate-600">
                        Most depended-on:{' '}
                        <span className="font-mono text-slate-900">{topDependent.path}</span> (
                        {topDependent.value} dependents)
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-amber-700">
                    Dependency analysis status: {analysis.dependency_status}
                  </p>
                )}
              </section>
              <section className="rounded-lg border border-slate-200 bg-white p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">Change Impact</h3>
                    <p className="mt-1 text-xs text-slate-600">
                      Compare two commits and see which files may be affected.
                    </p>
                  </div>
                  <Link
                    to={`/repo/${repositoryId}/impact`}
                    className="shrink-0 text-xs font-medium text-slate-900 underline hover:text-slate-600"
                  >
                    Analyze impact →
                  </Link>
                </div>
                <p className="mt-4 text-xs text-slate-500">
                  Trace direct/indirect dependents, touched functions, and heuristic risk across
                  commits.
                </p>
              </section>
            </div>

            <ResultView analysis={analysis} metrics={metrics} history={history} />
          </>
        )}
      </div>
    </div>
  );
}

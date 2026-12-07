import { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ApiClientError } from '../api/client';
import { analyzeImpactApi, compareCommitsApi, fetchCommits } from '../api/impact';
import { ErrorBanner } from '../components/ErrorBanner';
import { ExpiredAnalysisNotice } from '../components/ExpiredAnalysisNotice';
import { HowToReadPanel } from '../components/HowToReadPanel';
import { InfoTip } from '../components/InfoTip';
import { LoadingState } from '../components/LoadingState';
import { RepoTabBar } from '../components/RepoTabBar';
import type {
  AffectedFile,
  CommitSummary,
  ComparisonResponse,
  ImpactResponse,
} from '../types/impact';

const HEX_SHA_RE = /^(?:[0-9a-fA-F]{7,40}|[0-9a-fA-F]{64})$/;

export function isValidShaInput(val: string): boolean {
  return HEX_SHA_RE.test(val.trim());
}

export function riskCategoryBadgeClass(cat: 'Low' | 'Medium' | 'High' | null | undefined): string {
  if (cat === 'Low') return 'bg-emerald-50 text-emerald-800 border-emerald-200';
  if (cat === 'Medium') return 'bg-amber-50 text-amber-800 border-amber-200';
  if (cat === 'High') return 'bg-rose-50 text-rose-800 border-rose-200';
  return 'bg-slate-100 text-slate-700 border-slate-200';
}

export function ChangeImpactPage() {
  const { repositoryId } = useParams<{ repositoryId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();

  const [commits, setCommits] = useState<CommitSummary[]>([]);
  const [commitsTotal, setCommitsTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [commitQuery, setCommitQuery] = useState('');
  const [loadingCommits, setLoadingCommits] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [insufficientHistory, setInsufficientHistory] = useState(false);
  const [commitsError, setCommitsError] = useState<string | null>(null);

  const [baseSha, setBaseSha] = useState(searchParams.get('base') || '');
  const [targetSha, setTargetSha] = useState(searchParams.get('target') || '');
  const [maxDepth, setMaxDepth] = useState(3);

  const [comparing, setComparing] = useState(false);
  const [analyzingImpact, setAnalyzingImpact] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [impactError, setImpactError] = useState<string | null>(null);

  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [impactData, setImpactData] = useState<ImpactResponse | null>(null);
  const [showFormula, setShowFormula] = useState(false);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [categoryFilter, setCategoryFilter] = useState('ALL');

  useEffect(() => {
    if (!repositoryId) return;
    let cancelled = false;
    setLoadingCommits(true);
    setCommitsError(null);
    setNotFound(false);
    setInsufficientHistory(false);

    fetchCommits(repositoryId, 50, 0, commitQuery || undefined)
      .then((res) => {
        if (cancelled) return;
        setCommits(res.items);
        setCommitsTotal(res.total);
        setHasMore(res.has_more);
        if (res.total < 2) {
          setInsufficientHistory(true);
        } else {
          if (!targetSha && res.items.length >= 1) setTargetSha(res.items[0].sha);
          if (!baseSha && res.items.length >= 2) setBaseSha(res.items[1].sha);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.code === 'REPOSITORY_NOT_FOUND') {
          setNotFound(true);
        } else if (err instanceof ApiClientError && err.code === 'INSUFFICIENT_HISTORY') {
          setInsufficientHistory(true);
        } else if (err instanceof ApiClientError) {
          setCommitsError(err.message);
        } else {
          setCommitsError('Failed to load commits.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingCommits(false);
      });

    return () => {
      cancelled = true;
    };
  }, [repositoryId, commitQuery]);

  const loadMoreCommits = () => {
    if (!repositoryId) return;
    fetchCommits(repositoryId, 50, commits.length, commitQuery || undefined).then((res) => {
      setCommits((prev) => [...prev, ...res.items]);
      setHasMore(res.has_more);
    });
  };

  const runAnalysis = async (depthOverride?: number) => {
    if (!repositoryId) return;
    const b = baseSha.trim();
    const t = targetSha.trim();
    if (!b || !t || b === t) return;

    const depthToUse = depthOverride ?? maxDepth;
    setSearchParams({ base: b, target: t });
    setComparing(true);
    setAnalyzingImpact(false);
    setCompareError(null);
    setImpactError(null);
    setComparison(null);
    setImpactData(null);

    try {
      const comp = await compareCommitsApi(repositoryId, b, t);
      setComparison(comp);
      setComparing(false);

      setAnalyzingImpact(true);
      try {
        const imp = await analyzeImpactApi(repositoryId, b, t, depthToUse);
        setImpactData(imp);
      } catch (err) {
        setImpactError(
          err instanceof ApiClientError ? err.message : 'Impact analysis failed.'
        );
      } finally {
        setAnalyzingImpact(false);
      }
    } catch (err) {
      setComparing(false);
      setCompareError(err instanceof ApiClientError ? err.message : 'Comparison failed.');
    }
  };

  const filteredFiles = useMemo(() => {
    if (!comparison) return [];
    return comparison.files
      .filter((f) => {
        if (statusFilter !== 'ALL' && f.status !== statusFilter) return false;
        if (categoryFilter !== 'ALL' && f.category !== categoryFilter) return false;
        return true;
      })
      .sort((a, b) => b.additions + b.deletions - (a.additions + a.deletions));
  }, [comparison, statusFilter, categoryFilter]);

  if (!repositoryId) return null;

  const sameCommit = baseSha.trim() !== '' && baseSha.trim() === targetSha.trim();
  const canCompare =
    isValidShaInput(baseSha) && isValidShaInput(targetSha) && !sameCommit && !comparing && !analyzingImpact;

  const renderAffectedRow = (item: AffectedFile) => (
    <tr key={item.path} className="border-b border-slate-100 last:border-0">
      <td className="py-2 pr-3 font-mono text-xs">
        <Link
          to={`/repo/${repositoryId}/code?file=${encodeURIComponent(item.path)}`}
          className="text-slate-900 underline hover:text-slate-600"
        >
          {item.path}
        </Link>
        <div className="mt-0.5 flex flex-wrap gap-1">
          {item.is_test_file && (
            <span className="rounded bg-blue-50 px-1.5 py-0.5 text-[10px] text-blue-700">test</span>
          )}
          {item.in_cycle && (
            <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[10px] text-rose-700">cycle</span>
          )}
          {item.imports_deleted_file && (
            <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] text-amber-800">
              imports deleted file
            </span>
          )}
        </div>
      </td>
      <td className="py-2 pr-3 text-xs text-slate-600">{item.reason}</td>
      <td className="py-2 pr-3 text-right text-xs">{item.distance}</td>
      <td className="py-2 text-right text-xs">{item.dependents_count}</td>
    </tr>
  );

  return (
    <div>
      <RepoTabBar repositoryId={repositoryId} />
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        <HowToReadPanel
          whatItDoes="Compares two commits, traces direct and indirect dependents in the dependency graph, and computes a heuristic change-risk estimate."
          howToUse="Choose Base (older) and Target (newer) commits, then click Compare & Analyze Impact."
          whatResultsMean="Comparison, dependency impact, and touched functions are measured from Git and the AST/graph. Risk score and test guidance are heuristic estimates."
          nextLinks={[
            { label: 'Overview →', to: `/repo/${repositoryId}` },
            { label: 'Code Analysis →', to: `/repo/${repositoryId}/code` },
            { label: 'Dependencies →', to: `/repo/${repositoryId}/dependencies` },
          ]}
        />

        {loadingCommits && <LoadingState />}
        {notFound && <ExpiredAnalysisNotice />}
        {commitsError && <ErrorBanner message={commitsError} />}

        {insufficientHistory && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
            This repository has fewer than 2 commits, so commit comparison is not available.
          </div>
        )}

        {!loadingCommits && !notFound && !commitsError && !insufficientHistory && (
          <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">
                Select Commits to Compare
                <InfoTip term="base_target_commit" label="Base and target commits" />
              </h2>
              <input
                type="text"
                value={commitQuery}
                onChange={(e) => setCommitQuery(e.target.value)}
                placeholder="Search commit messages..."
                aria-label="Search commit messages"
                className="rounded border border-slate-300 px-3 py-1 text-xs"
              />
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <label className="block text-xs font-medium text-slate-700">Base Commit</label>
                <select
                  value={commits.some((c) => c.sha === baseSha) ? baseSha : ''}
                  onChange={(e) => setBaseSha(e.target.value)}
                  aria-label="Base commit select"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="">Select a commit...</option>
                  {commits.map((c) => (
                    <option key={c.sha} value={c.sha}>
                      {c.short_sha} · {c.subject.slice(0, 60)}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={baseSha}
                  onChange={(e) => setBaseSha(e.target.value)}
                  placeholder="Or paste commit SHA (7-40 hex chars)"
                  aria-label="Base commit SHA"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                />
              </div>

              <div className="space-y-2">
                <label className="block text-xs font-medium text-slate-700">Target Commit</label>
                <select
                  value={commits.some((c) => c.sha === targetSha) ? targetSha : ''}
                  onChange={(e) => setTargetSha(e.target.value)}
                  aria-label="Target commit select"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="">Select a commit...</option>
                  {commits.map((c) => (
                    <option key={c.sha} value={c.sha}>
                      {c.short_sha} · {c.subject.slice(0, 60)}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={targetSha}
                  onChange={(e) => setTargetSha(e.target.value)}
                  placeholder="Or paste commit SHA (7-40 hex chars)"
                  aria-label="Target commit SHA"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={!canCompare}
                onClick={() => runAnalysis()}
                className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:bg-slate-400"
              >
                Compare &amp; Analyze Impact
              </button>
              <button
                type="button"
                onClick={() => {
                  const tmp = baseSha;
                  setBaseSha(targetSha);
                  setTargetSha(tmp);
                }}
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-700 hover:bg-slate-50"
              >
                Swap
              </button>
              {hasMore && (
                <button
                  type="button"
                  onClick={loadMoreCommits}
                  className="text-xs text-slate-600 underline"
                >
                  Load more ({commits.length} of {commitsTotal})
                </button>
              )}
              {sameCommit && (
                <span className="text-xs text-amber-700">
                  Base and Target are the same commit. Choose two different commits.
                </span>
              )}
            </div>
          </section>
        )}

        {comparing && <LoadingState />}
        {compareError && <ErrorBanner message={compareError} />}

        {comparison && (
          <>
            {/* Comparison Summary */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  Comparison Summary{' '}
                  <span className="ml-2 rounded bg-slate-100 px-2 py-0.5 text-[10px] font-normal text-slate-600">
                    Measured from Git
                  </span>
                </h3>
                <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">
                  {comparison.relationship}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
                <div className="rounded bg-slate-50 p-2.5">
                  <p className="text-slate-500">Files Changed</p>
                  <p className="text-base font-semibold">{comparison.summary.files_changed}</p>
                </div>
                <div className="rounded bg-slate-50 p-2.5">
                  <p className="text-slate-500">Added / Mod / Del</p>
                  <p className="text-base font-semibold">
                    {comparison.summary.added} / {comparison.summary.modified} /{' '}
                    {comparison.summary.deleted}
                  </p>
                </div>
                <div className="rounded bg-slate-50 p-2.5">
                  <p className="text-slate-500">Additions</p>
                  <p className="text-base font-semibold text-emerald-700">
                    +{comparison.summary.additions}
                  </p>
                </div>
                <div className="rounded bg-slate-50 p-2.5">
                  <p className="text-slate-500">Deletions</p>
                  <p className="text-base font-semibold text-rose-700">
                    -{comparison.summary.deletions}
                  </p>
                </div>
                <div className="rounded bg-slate-50 p-2.5">
                  <p className="text-slate-500">Binary Files</p>
                  <p className="text-base font-semibold">{comparison.summary.binary_files}</p>
                </div>
              </div>
              {comparison.warnings.length > 0 && (
                <div className="rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  {comparison.warnings.join(' ')}
                </div>
              )}
            </section>

            {/* Changed Files Table */}
            <section className="rounded-lg border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">Changed Files</h3>
                <div className="flex gap-2 text-xs">
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    aria-label="Filter by status"
                    className="rounded border border-slate-300 px-2 py-1"
                  >
                    <option value="ALL">All statuses</option>
                    <option value="added">Added</option>
                    <option value="modified">Modified</option>
                    <option value="deleted">Deleted</option>
                  </select>
                  <select
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                    aria-label="Filter by category"
                    className="rounded border border-slate-300 px-2 py-1"
                  >
                    <option value="ALL">All categories</option>
                    <option value="source">Source</option>
                    <option value="test">Test</option>
                    <option value="config">Config</option>
                    <option value="docs">Docs</option>
                    <option value="ignored">Ignored</option>
                    <option value="other">Other</option>
                  </select>
                </div>
              </div>
              <div className="mt-3 max-h-72 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">Path</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 text-right">+/-</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredFiles.map((f) => (
                      <tr key={f.path} className="border-b border-slate-100 last:border-0">
                        <td className="py-1.5 pr-3 font-mono">
                          <Link
                            to={`/repo/${repositoryId}/code?file=${encodeURIComponent(f.path)}`}
                            className="text-slate-900 underline"
                          >
                            {f.path}
                          </Link>
                        </td>
                        <td className="py-1.5 pr-3">{f.status}</td>
                        <td className="py-1.5 pr-3">{f.category}</td>
                        <td className="py-1.5 text-right">
                          +{f.additions} / -{f.deletions}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {analyzingImpact && (
          <div className="rounded-lg border border-slate-200 bg-white p-5 text-sm text-slate-700">
            Analyzing dependencies at the selected commits… this can take up to a minute on large
            repositories.
          </div>
        )}
        {impactError && <ErrorBanner message={impactError} />}

        {impactData && (
          <>
            {/* Risk Panel */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  Risk Assessment
                  <InfoTip term="risk_score" label="Risk score" />
                  <span className="ml-2 rounded bg-amber-50 px-2 py-0.5 text-[10px] font-normal text-amber-800">
                    Estimated (heuristic)
                  </span>
                </h3>
                {impactData.risk.status === 'ok' && impactData.risk.category && (
                  <span
                    className={`rounded border px-2.5 py-0.5 text-xs font-semibold ${riskCategoryBadgeClass(impactData.risk.category)}`}
                  >
                    {impactData.risk.score} / 100 · {impactData.risk.category}
                  </span>
                )}
              </div>

              <p className="text-xs text-slate-600">{impactData.risk.disclaimer}</p>
              <p className="text-xs text-slate-500">
                Data completeness:{' '}
                <span className="font-semibold text-slate-800">
                  {Math.round(impactData.risk.data_completeness * 100)}%
                </span>
                <InfoTip term="data_completeness" label="Data completeness" />
              </p>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">Factor</th>
                      <th className="py-2 pr-3 text-right">Weight</th>
                      <th className="py-2 pr-3 text-right">Points</th>
                      <th className="py-2">Measured Input &amp; Explanation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {impactData.risk.factors.map((fac) => (
                      <tr key={fac.id} className="border-b border-slate-100 last:border-0">
                        <td className="py-2 pr-3 font-medium text-slate-800">{fac.label}</td>
                        <td className="py-2 pr-3 text-right">{fac.weight}</td>
                        <td className="py-2 pr-3 text-right">
                          {fac.available && fac.points !== null ? fac.points : 'N/A'}
                        </td>
                        <td className="py-2 text-slate-600">{fac.explanation}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <button
                type="button"
                onClick={() => setShowFormula((v) => !v)}
                className="text-xs font-medium text-slate-800 underline"
              >
                {showFormula ? 'Hide formula & limitations' : 'How this score is calculated'}
              </button>
              {showFormula && (
                <div className="rounded bg-slate-50 p-3 text-xs text-slate-600 space-y-1">
                  <p className="font-mono">{impactData.risk.formula_text}</p>
                  <ul className="list-disc pl-4">
                    {impactData.risk.limitations.map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                </div>
              )}
            </section>

            {/* Impact Sections */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  Dependency Impact
                  <span className="ml-2 rounded bg-slate-100 px-2 py-0.5 text-[10px] font-normal text-slate-600">
                    Measured from dependency graph
                  </span>
                </h3>
                <div className="flex items-center gap-2 text-xs">
                  <span>Max depth:</span>
                  <select
                    value={maxDepth}
                    onChange={(e) => {
                      const d = Number(e.target.value);
                      setMaxDepth(d);
                      runAnalysis(d);
                    }}
                    aria-label="Max depth"
                    className="rounded border border-slate-300 px-2 py-1"
                  >
                    {[1, 2, 3, 4, 5, 6].map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {impactData.impact.graph_basis?.target && (
                <p className="text-xs text-slate-500">
                  Dependency graph built from target commit{' '}
                  <span className="font-mono">
                    {impactData.impact.graph_basis.target.sha.slice(0, 7)}
                  </span>{' '}
                  ({impactData.impact.graph_basis.target.source})
                </p>
              )}

              {impactData.impact.status !== 'ok' && (
                <div className="rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  {impactData.impact.reason}
                </div>
              )}

              {impactData.impact.status === 'ok' && (
                <div className="space-y-4">
                  <div>
                    <h4 className="text-xs font-semibold text-slate-800">
                      Direct Impact ({impactData.impact.direct.length})
                      <InfoTip term="direct_impact" label="Direct impact" />
                    </h4>
                    {impactData.impact.direct.length === 0 ? (
                      <p className="mt-1 text-xs text-slate-500">No direct dependents found.</p>
                    ) : (
                      <table className="mt-2 w-full text-left">
                        <thead>
                          <tr className="border-b border-slate-200 text-xs text-slate-500">
                            <th className="py-1.5 pr-3">File</th>
                            <th className="py-1.5 pr-3">Reason</th>
                            <th className="py-1.5 pr-3 text-right">Dist</th>
                            <th className="py-1.5 text-right">Dependents</th>
                          </tr>
                        </thead>
                        <tbody>{impactData.impact.direct.map(renderAffectedRow)}</tbody>
                      </table>
                    )}
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-slate-800">
                      Indirect (Potential) Impact ({impactData.impact.indirect.length})
                      <InfoTip term="indirect_impact" label="Indirect impact" />
                    </h4>
                    <p className="text-[11px] text-slate-500">
                      Potential effects through chains of imports within depth {maxDepth}, not
                      confirmed breakage.
                    </p>
                    {impactData.impact.indirect.length === 0 ? (
                      <p className="mt-1 text-xs text-slate-500">No indirect dependents found.</p>
                    ) : (
                      <table className="mt-2 w-full text-left">
                        <thead>
                          <tr className="border-b border-slate-200 text-xs text-slate-500">
                            <th className="py-1.5 pr-3">File</th>
                            <th className="py-1.5 pr-3">Reason</th>
                            <th className="py-1.5 pr-3 text-right">Dist</th>
                            <th className="py-1.5 text-right">Dependents</th>
                          </tr>
                        </thead>
                        <tbody>{impactData.impact.indirect.map(renderAffectedRow)}</tbody>
                      </table>
                    )}
                  </div>
                </div>
              )}
            </section>

            {/* Test Guidance */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-semibold text-slate-900">
                Recommended Testing Targets
                <InfoTip term="test_linkage" label="Test linkage" />
                <span className="ml-2 rounded bg-amber-50 px-2 py-0.5 text-[10px] font-normal text-amber-800">
                  Estimated (heuristic)
                </span>
              </h3>
              <p className="text-xs text-slate-600">{impactData.test_guidance.disclaimer}</p>
              {impactData.test_guidance.test_files_detected === 0 ? (
                <p className="text-xs text-slate-500">No test files were detected.</p>
              ) : impactData.test_guidance.targets.length === 0 ? (
                <p className="text-xs text-slate-500">No specific test targets identified.</p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {impactData.test_guidance.targets.map((t, i) => (
                    <li key={`${t.path}:${i}`} className="rounded bg-slate-50 p-2.5">
                      <span className="font-mono font-semibold text-slate-900">{t.path}</span>{' '}
                      <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] text-slate-700">
                        {t.kind}
                      </span>
                      <p className="mt-0.5 text-slate-600">{t.reason}</p>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </div>
    </div>
  );
}

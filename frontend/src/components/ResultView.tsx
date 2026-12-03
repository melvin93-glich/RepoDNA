import type { AnalyzeResponse, HistoryResponse, MetricsResponse } from '../types/api';

interface ResultViewProps {
  analysis: AnalyzeResponse;
  metrics: MetricsResponse;
  history: HistoryResponse;
}

function formatDate(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function ResultView({ analysis, metrics, history }: ResultViewProps) {
  const { totals, language_breakdown, churn, rankings } = metrics;

  return (
    <div className="space-y-6">
      {/* Repository Overview */}
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-semibold text-slate-900">
            {analysis.owner}/{analysis.repo}
          </h2>
          <a
            href={analysis.url}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-slate-500 underline hover:text-slate-800"
          >
            {analysis.url}
          </a>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          <div className="rounded-md bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Commits</p>
            <p className="text-lg font-semibold text-slate-900">
              {history.history_available ? history.total_commits.toLocaleString() : 'N/A'}
            </p>
          </div>
          <div className="rounded-md bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Contributors</p>
            <p className="text-lg font-semibold text-slate-900">
              {history.history_available ? history.total_contributors.toLocaleString() : 'N/A'}
            </p>
          </div>
          <div className="rounded-md bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Age (days)</p>
            <p className="text-lg font-semibold text-slate-900">
              {history.age_days !== null ? Math.round(history.age_days).toLocaleString() : 'N/A'}
            </p>
          </div>
          <div className="rounded-md bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Total Files</p>
            <p className="text-lg font-semibold text-slate-900">
              {totals.total_files.toLocaleString()}
            </p>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-6 text-xs text-slate-600">
          <span>First commit: {formatDate(history.first_commit_date)}</span>
          <span>Latest commit: {formatDate(history.latest_commit_date)}</span>
          <span>Source files: {totals.source_files.toLocaleString()}</span>
          <span>Code lines: {totals.code_lines.toLocaleString()}</span>
        </div>
      </section>

      {/* Warnings */}
      {analysis.warnings.length > 0 && (
        <section className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <h3 className="text-sm font-semibold text-amber-900">Warnings</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-800">
            {analysis.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Language Breakdown */}
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900">Language Breakdown</h3>
        {language_breakdown.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500">No recognized language files found.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs text-slate-500">
                  <th className="py-2 pr-4">Language</th>
                  <th className="py-2 pr-4 text-right">Files</th>
                  <th className="py-2 pr-4 text-right">Code Lines</th>
                  <th className="py-2 text-right">Share %</th>
                </tr>
              </thead>
              <tbody>
                {language_breakdown.map((lang) => (
                  <tr key={lang.language} className="border-b border-slate-100 last:border-0">
                    <td className="py-2 pr-4 font-medium text-slate-800">{lang.language}</td>
                    <td className="py-2 pr-4 text-right text-slate-700">
                      {lang.files.toLocaleString()}
                    </td>
                    <td className="py-2 pr-4 text-right text-slate-700">
                      {lang.code_lines.toLocaleString()}
                    </td>
                    <td className="py-2 text-right text-slate-700">{lang.share_percent}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Churn & Heuristic Indicators */}
      {history.history_available && churn && (
        <section className="grid gap-6 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-slate-900">Code Churn</h3>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between">
                <dt className="text-slate-600">Total Additions</dt>
                <dd className="font-medium text-emerald-700">
                  +{churn.total_additions.toLocaleString()}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-600">Total Deletions</dt>
                <dd className="font-medium text-rose-700">
                  -{churn.total_deletions.toLocaleString()}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-600">Total Changes</dt>
                <dd className="font-medium text-slate-900">
                  {churn.total_changes.toLocaleString()}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-600">Recent Changes</dt>
                <dd className="font-medium text-slate-900">
                  {churn.recent_changes.toLocaleString()}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-slate-900">
              Fix-Keyword Counts{' '}
              <span className="font-normal text-slate-500">(heuristic keyword matches)</span>
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              Commits matching at least one keyword:{' '}
              <span className="font-semibold text-slate-800">
                {history.heuristic_indicators.indicator_commit_count.toLocaleString()}
              </span>
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {Object.entries(history.heuristic_indicators.keyword_counts).map(([kw, count]) => (
                <span
                  key={kw}
                  className="rounded-md bg-slate-100 px-2.5 py-1 text-xs text-slate-700"
                >
                  {kw}: <span className="font-semibold">{count}</span>
                </span>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Top 10 Files by Changes */}
      {rankings.most_changed_files && rankings.most_changed_files.length > 0 && (
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Top 10 Files by Changes</h3>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs text-slate-500">
                  <th className="py-2 pr-4">File</th>
                  <th className="py-2 text-right">Total Changes</th>
                </tr>
              </thead>
              <tbody>
                {rankings.most_changed_files.map((item) => (
                  <tr key={item.path} className="border-b border-slate-100 last:border-0">
                    <td className="py-2 pr-4 font-mono text-xs text-slate-800">{item.path}</td>
                    <td className="py-2 text-right text-slate-700">
                      {item.value.toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

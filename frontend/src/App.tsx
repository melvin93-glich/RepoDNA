import { useState } from 'react';
import {
  analyzeRepository,
  ApiClientError,
  fetchHistory,
  fetchMetrics,
} from './api/client';
import { ErrorBanner } from './components/ErrorBanner';
import { Header } from './components/Header';
import { LoadingState } from './components/LoadingState';
import { RepoForm } from './components/RepoForm';
import { ResultView } from './components/ResultView';
import type { AnalyzeResponse, HistoryResponse, MetricsResponse } from './types/api';

export function App() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [history, setHistory] = useState<HistoryResponse | null>(null);

  const handleAnalyze = async (url: string) => {
    setLoading(true);
    setError(null);
    setAnalysis(null);
    setMetrics(null);
    setHistory(null);

    try {
      const analyzeRes = await analyzeRepository(url);
      const [metricsRes, historyRes] = await Promise.all([
        fetchMetrics(analyzeRes.repository_id),
        fetchHistory(analyzeRes.repository_id),
      ]);
      setAnalysis(analyzeRes);
      setMetrics(metricsRes);
      setHistory(historyRes);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError('An unexpected error occurred.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header />
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-8">
        <section className="rounded-lg border border-slate-200 bg-white p-6">
          <h2 className="text-base font-semibold text-slate-900">
            Analyze a Public GitHub Repository
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Enter a public GitHub repository URL to inspect its language composition, line counts,
            commit history, and code churn.
          </p>
          <div className="mt-4">
            <RepoForm loading={loading} onSubmit={handleAnalyze} />
          </div>
        </section>

        {loading && <LoadingState />}
        {error && <ErrorBanner message={error} />}
        {analysis && metrics && history && (
          <ResultView analysis={analysis} metrics={metrics} history={history} />
        )}
      </main>
    </div>
  );
}

export default App;

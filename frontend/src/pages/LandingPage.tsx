import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { analyzeRepository, ApiClientError } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { LoadingState } from '../components/LoadingState';
import { RepoForm } from '../components/RepoForm';

export function LandingPage() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleAnalyze = async (url: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await analyzeRepository(url);
      navigate(`/repo/${res.repository_id}`, { state: { analysis: res } });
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
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8">
      <section className="rounded-lg border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">
          Analyze a Public GitHub Repository
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Enter a public GitHub repository URL to inspect its language composition, line counts,
          commit history, code complexity, and internal dependency graph.
        </p>
        <div className="mt-4">
          <RepoForm loading={loading} onSubmit={handleAnalyze} />
        </div>
      </section>

      {loading && <LoadingState />}
      {error && <ErrorBanner message={error} />}
    </div>
  );
}

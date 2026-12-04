import { Link } from 'react-router-dom';

export function ExpiredAnalysisNotice() {
  return (
    <div className="rounded-lg border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
      <p className="font-semibold">This analysis is no longer available</p>
      <p className="mt-1 text-amber-800">
        Results are kept in memory and cleared when the server restarts. Analyze the repository
        again.
      </p>
      <Link
        to="/"
        className="mt-4 inline-block rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800"
      >
        Back to Landing Page
      </Link>
    </div>
  );
}

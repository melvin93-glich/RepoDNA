import { useState, type FormEvent } from 'react';

interface RepoFormProps {
  loading: boolean;
  onSubmit: (url: string) => void;
}

export function RepoForm({ loading, onSubmit }: RepoFormProps) {
  const [url, setUrl] = useState('');
  const [clientError, setClientError] = useState<string | null>(null);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = url.trim();
    if (!trimmed) return;

    if (!trimmed.startsWith('https://github.com/')) {
      setClientError('URL should start with https://github.com/');
      return;
    }

    setClientError(null);
    onSubmit(trimmed);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          type="text"
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            if (clientError) setClientError(null);
          }}
          placeholder="https://github.com/owner/repository"
          disabled={loading}
          className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
        />
        <button
          type="submit"
          disabled={loading || !url.trim()}
          className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400"
        >
          Analyze Repository
        </button>
      </div>
      {clientError && <p className="text-xs text-amber-700">{clientError}</p>}
    </form>
  );
}

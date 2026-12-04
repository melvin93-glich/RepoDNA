import { useState } from 'react';
import { Link } from 'react-router-dom';

interface HowToReadPanelProps {
  title?: string;
  whatItDoes: string;
  howToUse: string;
  whatResultsMean: string;
  nextLinks: Array<{ label: string; to: string }>;
}

export function HowToReadPanel({
  title = 'How to read this page',
  whatItDoes,
  howToUse,
  whatResultsMean,
  nextLinks,
}: HowToReadPanelProps) {
  const [open, setOpen] = useState(false);

  return (
    <section className="rounded-lg border border-slate-200 bg-white">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-medium text-slate-800 hover:bg-slate-50"
      >
        <span>{title}</span>
        <span className="text-xs text-slate-500">{open ? 'Hide' : 'Show'}</span>
      </button>
      {open && (
        <div className="grid gap-4 border-t border-slate-200 px-4 py-3 text-xs text-slate-600 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="font-semibold text-slate-800">What this page does</p>
            <p className="mt-1">{whatItDoes}</p>
          </div>
          <div>
            <p className="font-semibold text-slate-800">How to use it</p>
            <p className="mt-1">{howToUse}</p>
          </div>
          <div>
            <p className="font-semibold text-slate-800">What the results mean</p>
            <p className="mt-1">{whatResultsMean}</p>
          </div>
          <div>
            <p className="font-semibold text-slate-800">Where to go next</p>
            <ul className="mt-1 space-y-1">
              {nextLinks.map((lnk) => (
                <li key={lnk.to}>
                  <Link to={lnk.to} className="text-slate-900 underline hover:text-slate-600">
                    {lnk.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}

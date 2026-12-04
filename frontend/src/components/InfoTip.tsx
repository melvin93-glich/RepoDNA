import { useId, useState } from 'react';
import { GLOSSARY, type GlossaryKey } from '../constants/glossary';

interface InfoTipProps {
  term: GlossaryKey;
  label?: string;
}

export function InfoTip({ term, label }: InfoTipProps) {
  const [open, setOpen] = useState(false);
  const tipId = useId();
  const text = GLOSSARY[term];

  return (
    <span
      className="relative inline-flex items-center"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setOpen(false);
        }
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape') setOpen(false);
      }}
    >
      <button
        type="button"
        aria-label={label ? `Info about ${label}` : `Info about ${term.replace(/_/g, ' ')}`}
        aria-expanded={open}
        aria-describedby={open ? tipId : undefined}
        onClick={() => setOpen((prev) => !prev)}
        className="ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-slate-300 bg-slate-100 text-[10px] font-semibold text-slate-600 hover:bg-slate-200 focus:outline-none focus:ring-2 focus:ring-slate-500"
      >
        ?
      </button>
      {open && (
        <div
          id={tipId}
          role="tooltip"
          className="absolute bottom-full left-1/2 z-30 mb-2 w-64 -translate-x-1/2 rounded-md border border-slate-200 bg-slate-900 p-2.5 text-left text-xs font-normal leading-relaxed text-white shadow-lg"
        >
          {text}
        </div>
      )}
    </span>
  );
}

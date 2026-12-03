export function Header() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">RepoDNA</h1>
          <p className="text-sm text-slate-600">AI-powered codebase intelligence</p>
        </div>
        <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
          Day 1 · Git &amp; Codebase Analysis
        </span>
      </div>
    </header>
  );
}

import { Link, useLocation } from 'react-router-dom';

interface RepoTabBarProps {
  repositoryId: string;
}

export function RepoTabBar({ repositoryId }: RepoTabBarProps) {
  const { pathname } = useLocation();
  const base = `/repo/${repositoryId}`;

  const tabs = [
    { label: 'Overview', to: base, active: pathname === base },
    { label: 'Code Analysis', to: `${base}/code`, active: pathname.startsWith(`${base}/code`) },
    {
      label: 'Dependencies',
      to: `${base}/dependencies`,
      active: pathname.startsWith(`${base}/dependencies`),
    },
    {
      label: 'Change Impact',
      to: `${base}/impact`,
      active: pathname.startsWith(`${base}/impact`),
    },
  ];

  return (
    <nav aria-label="Repository sections" className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl gap-6 px-4">
        {tabs.map((tab) => (
          <Link
            key={tab.to}
            to={tab.to}
            className={`border-b-2 py-3 text-sm font-medium transition ${
              tab.active
                ? 'border-slate-900 text-slate-900'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            {tab.label}
          </Link>
        ))}
      </div>
    </nav>
  );
}

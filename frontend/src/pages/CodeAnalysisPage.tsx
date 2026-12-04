import { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ApiClientError, fetchCodeAnalysis, fetchFileCodeAnalysis } from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { ExpiredAnalysisNotice } from '../components/ExpiredAnalysisNotice';
import { HowToReadPanel } from '../components/HowToReadPanel';
import { InfoTip } from '../components/InfoTip';
import { LoadingState } from '../components/LoadingState';
import { RepoTabBar } from '../components/RepoTabBar';
import { getComplexityBand } from '../constants/glossary';
import type {
  CodeAnalysisSummary,
  FileCodeAnalysisResponse,
  FileCodeSummary,
} from '../types/api';
import { buildFileTree, type TreeNode } from '../utils/fileTree';

type SortKey = 'cyclomatic_complexity' | 'length_lines' | 'max_nesting_depth';

function BandBadge({ complexity }: { complexity: number }) {
  const band = getComplexityBand(complexity);
  const styles =
    band === 'low'
      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
      : band === 'moderate'
        ? 'bg-amber-50 text-amber-700 border-amber-200'
        : 'bg-rose-50 text-rose-700 border-rose-200';
  return (
    <span
      className={`ml-1.5 inline-block rounded border px-1.5 py-0.5 text-[10px] font-medium ${styles}`}
    >
      {band}
    </span>
  );
}

function TreeBranch({
  nodes,
  selectedPath,
  onSelect,
}: {
  nodes: TreeNode<FileCodeSummary>[];
  selectedPath: string | null;
  onSelect: (path: string) => void;
}) {
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  return (
    <ul className="space-y-0.5 text-xs">
      {nodes.map((node) => {
        if (node.isDir) {
          const isCollapsed = !!collapsed[node.path];
          return (
            <li key={`dir:${node.path}`}>
              <button
                type="button"
                onClick={() => setCollapsed((p) => ({ ...p, [node.path]: !isCollapsed }))}
                className="flex w-full items-center gap-1 rounded px-1.5 py-1 text-left font-medium text-slate-700 hover:bg-slate-100"
              >
                <span className="w-3 text-slate-400">{isCollapsed ? '▸' : '▾'}</span>
                <span className="truncate">{node.name}</span>
              </button>
              {!isCollapsed && (
                <div className="ml-3 border-l border-slate-200 pl-2">
                  <TreeBranch nodes={node.children} selectedPath={selectedPath} onSelect={onSelect} />
                </div>
              )}
            </li>
          );
        }

        const f = node.file!;
        const active = selectedPath === f.path;
        return (
          <li key={`file:${f.path}`}>
            <button
              type="button"
              onClick={() => onSelect(f.path)}
              className={`flex w-full items-center justify-between gap-1 rounded px-2 py-1 text-left ${
                active ? 'bg-slate-900 text-white' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              <span className="truncate font-mono">{node.name}</span>
              {f.parse_status !== 'ok' && (
                <span
                  className={`shrink-0 rounded px-1 text-[10px] ${
                    active ? 'bg-slate-700 text-slate-200' : 'bg-amber-100 text-amber-800'
                  }`}
                >
                  {f.parse_status === 'unsupported_language' ? 'unsup' : f.parse_status}
                </span>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function CodeAnalysisPage() {
  const { repositoryId } = useParams<{ repositoryId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedPath = searchParams.get('file');

  const [loadingList, setLoadingList] = useState(true);
  const [loadProgress, setLoadProgress] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<CodeAnalysisSummary | null>(null);
  const [files, setFiles] = useState<FileCodeSummary[]>([]);

  const [search, setSearch] = useState('');
  const [langFilter, setLangFilter] = useState('ALL');

  const [loadingFile, setLoadingFile] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [fileDetail, setFileDetail] = useState<FileCodeAnalysisResponse | null>(null);
  const [sortBy, setSortBy] = useState<SortKey>('cyclomatic_complexity');

  useEffect(() => {
    if (!repositoryId) return;
    let cancelled = false;
    setLoadingList(true);
    setError(null);
    setNotFound(false);

    (async () => {
      try {
        const pageSize = 500;
        const first = await fetchCodeAnalysis(repositoryId, pageSize, 0);
        if (cancelled) return;
        let all = [...first.items];
        setSummary(first.summary);
        if (first.total > all.length) {
          setLoadProgress(`Loaded ${all.length} of ${first.total} files…`);
          let offset = all.length;
          while (offset < first.total) {
            const next = await fetchCodeAnalysis(repositoryId, pageSize, offset);
            if (cancelled) return;
            all = all.concat(next.items);
            offset += next.items.length;
            setLoadProgress(`Loaded ${all.length} of ${first.total} files…`);
            if (next.items.length === 0) break;
          }
        }
        setFiles(all);
        setLoadProgress(null);
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.code === 'REPOSITORY_NOT_FOUND') {
          setNotFound(true);
        } else if (err instanceof ApiClientError) {
          setError(err.message);
        } else {
          setError('Failed to load code analysis.');
        }
      } finally {
        if (!cancelled) setLoadingList(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [repositoryId]);

  useEffect(() => {
    if (!repositoryId || !selectedPath) {
      setFileDetail(null);
      setFileError(null);
      return;
    }
    let cancelled = false;
    setLoadingFile(true);
    setFileError(null);
    fetchFileCodeAnalysis(repositoryId, selectedPath)
      .then((res) => {
        if (!cancelled) setFileDetail(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setFileError(
            err instanceof ApiClientError ? err.message : 'Failed to load file details.'
          );
          setFileDetail(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingFile(false);
      });
    return () => {
      cancelled = true;
    };
  }, [repositoryId, selectedPath]);

  const languages = useMemo(() => {
    const set = new Set(files.map((f) => f.language));
    return ['ALL', ...Array.from(set).sort()];
  }, [files]);

  const filteredFiles = useMemo(() => {
    const q = search.trim().toLowerCase();
    return files.filter((f) => {
      if (langFilter !== 'ALL' && f.language !== langFilter) return false;
      if (q && !f.path.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [files, search, langFilter]);

  const tree = useMemo(() => buildFileTree(filteredFiles), [filteredFiles]);

  const sortedFunctions = useMemo(() => {
    if (!fileDetail) return [];
    return [...fileDetail.functions].sort((a, b) => b[sortBy] - a[sortBy] || a.start_line - b.start_line);
  }, [fileDetail, sortBy]);

  if (!repositoryId) return null;

  const selectFile = (path: string) => {
    setSearchParams({ file: path });
  };

  return (
    <div>
      <RepoTabBar repositoryId={repositoryId} />
      <div className="mx-auto max-w-6xl space-y-5 px-4 py-6">
        <HowToReadPanel
          whatItDoes="Shows AST-extracted functions, classes, and imports for Python, JavaScript, TypeScript, and Java files."
          howToUse="Browse or filter files on the left, then click a file to inspect its functions, complexity, and imports."
          whatResultsMean="Cyclomatic complexity counts independent paths (1–10 low, 11–20 moderate, 21+ high as a rule of thumb, not a verdict)."
          nextLinks={[
            { label: 'Overview →', to: `/repo/${repositoryId}` },
            { label: 'Dependencies Graph →', to: `/repo/${repositoryId}/dependencies` },
          ]}
        />

        {loadingList && <LoadingState />}
        {loadProgress && <p className="text-xs text-slate-500">{loadProgress}</p>}
        {notFound && <ExpiredAnalysisNotice />}
        {error && <ErrorBanner message={error} />}

        {!loadingList && !notFound && !error && summary && files.length === 0 && (
          <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-600">
            No supported files were found in this repository.
          </div>
        )}

        {!loadingList && !notFound && !error && files.length > 0 && (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left File Explorer */}
            <aside className="rounded-lg border border-slate-200 bg-white p-4 lg:col-span-4">
              <div className="space-y-2">
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Filter files by path..."
                  aria-label="Filter files by path"
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-xs focus:border-slate-900 focus:outline-none"
                />
                <select
                  value={langFilter}
                  onChange={(e) => setLangFilter(e.target.value)}
                  aria-label="Filter by language"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs focus:border-slate-900 focus:outline-none"
                >
                  {languages.map((l) => (
                    <option key={l} value={l}>
                      {l === 'ALL' ? 'All languages' : l}
                    </option>
                  ))}
                </select>
              </div>
              <div className="mt-3 max-h-[600px] overflow-y-auto">
                <TreeBranch nodes={tree} selectedPath={selectedPath} onSelect={selectFile} />
              </div>
            </aside>

            {/* Right File Detail */}
            <section className="space-y-5 lg:col-span-8">
              {!selectedPath && (
                <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                  No file selected — choose one on the left.
                </div>
              )}

              {selectedPath && loadingFile && <LoadingState />}
              {selectedPath && fileError && <ErrorBanner message={fileError} />}

              {fileDetail && (
                <>
                  <div className="rounded-lg border border-slate-200 bg-white p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h2 className="font-mono text-sm font-semibold text-slate-900">
                          {fileDetail.path}
                        </h2>
                        <p className="mt-1 text-xs text-slate-600">
                          Language: <span className="font-medium">{fileDetail.language}</span> ·
                          Parse status: <span className="font-medium">{fileDetail.parse_status}</span>
                          <InfoTip term="parse_status" label="Parse status" />
                        </p>
                      </div>
                      <Link
                        to={`/repo/${repositoryId}/dependencies?file=${encodeURIComponent(fileDetail.path)}`}
                        className="text-xs font-medium text-slate-900 underline hover:text-slate-600"
                      >
                        View this file&apos;s dependencies →
                      </Link>
                    </div>

                    {fileDetail.parse_status !== 'ok' && fileDetail.parse_message && (
                      <div className="mt-3 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                        {fileDetail.parse_message}
                      </div>
                    )}

                    <div className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
                      <div className="rounded bg-slate-50 p-2.5">
                        <p className="text-slate-500">Functions</p>
                        <p className="text-base font-semibold">{fileDetail.function_count}</p>
                      </div>
                      <div className="rounded bg-slate-50 p-2.5">
                        <p className="text-slate-500">Classes</p>
                        <p className="text-base font-semibold">{fileDetail.class_count}</p>
                      </div>
                      <div className="rounded bg-slate-50 p-2.5">
                        <p className="text-slate-500">Imports</p>
                        <p className="text-base font-semibold">{fileDetail.import_count}</p>
                      </div>
                      <div className="rounded bg-slate-50 p-2.5">
                        <p className="text-slate-500">
                          Max CC
                          <InfoTip term="cyclomatic_complexity" label="Cyclomatic complexity" />
                        </p>
                        <p className="text-base font-semibold">
                          {fileDetail.max_cyclomatic_complexity}
                        </p>
                      </div>
                      <div className="rounded bg-slate-50 p-2.5">
                        <p className="text-slate-500">
                          Max Nesting
                          <InfoTip term="nesting_depth" label="Nesting depth" />
                        </p>
                        <p className="text-base font-semibold">{fileDetail.max_nesting_depth}</p>
                      </div>
                    </div>
                  </div>

                  {/* Functions Table */}
                  <div className="rounded-lg border border-slate-200 bg-white p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">Functions</h3>
                      <div className="flex items-center gap-2 text-xs">
                        <span className="text-slate-500">Sort by:</span>
                        <select
                          value={sortBy}
                          onChange={(e) => setSortBy(e.target.value as SortKey)}
                          aria-label="Sort functions by"
                          className="rounded border border-slate-300 px-2 py-1 text-xs"
                        >
                          <option value="cyclomatic_complexity">Complexity</option>
                          <option value="length_lines">Length</option>
                          <option value="max_nesting_depth">Nesting</option>
                        </select>
                      </div>
                    </div>

                    {sortedFunctions.length === 0 ? (
                      <p className="mt-3 text-xs text-slate-500">No functions found in this file.</p>
                    ) : (
                      <div className="mt-3 overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead>
                            <tr className="border-b border-slate-200 text-slate-500">
                              <th className="py-2 pr-3">Name</th>
                              <th className="py-2 pr-3">Kind</th>
                              <th className="py-2 pr-3">Lines</th>
                              <th className="py-2 pr-3 text-right">
                                Len
                                <InfoTip term="function_length" label="Function length" />
                              </th>
                              <th className="py-2 pr-3 text-right">Params</th>
                              <th className="py-2 pr-3 text-right">
                                CC
                                <InfoTip term="cyclomatic_complexity" label="Cyclomatic complexity" />
                              </th>
                              <th className="py-2 pr-3 text-right">
                                Branches
                                <InfoTip term="branch_count" label="Branch count" />
                              </th>
                              <th className="py-2 pr-3 text-right">Loops</th>
                              <th className="py-2 text-right">
                                Nesting
                                <InfoTip term="nesting_depth" label="Nesting depth" />
                              </th>
                            </tr>
                          </thead>
                          <tbody>
                            {sortedFunctions.map((fn) => (
                              <tr
                                key={`${fn.qualified_name}:${fn.start_line}`}
                                className="border-b border-slate-100 last:border-0"
                              >
                                <td className="py-2 pr-3 font-mono font-medium text-slate-900">
                                  {fn.qualified_name}
                                </td>
                                <td className="py-2 pr-3 text-slate-600">{fn.kind}</td>
                                <td className="py-2 pr-3 text-slate-600">
                                  {fn.start_line}–{fn.end_line}
                                </td>
                                <td className="py-2 pr-3 text-right">{fn.length_lines}</td>
                                <td className="py-2 pr-3 text-right">{fn.parameter_count}</td>
                                <td className="py-2 pr-3 text-right">
                                  {fn.cyclomatic_complexity}
                                  <BandBadge complexity={fn.cyclomatic_complexity} />
                                </td>
                                <td className="py-2 pr-3 text-right">{fn.branch_count}</td>
                                <td className="py-2 pr-3 text-right">{fn.loop_count}</td>
                                <td className="py-2 text-right">{fn.max_nesting_depth}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>

                  {/* Classes */}
                  {fileDetail.classes.length > 0 && (
                    <div className="rounded-lg border border-slate-200 bg-white p-5">
                      <h3 className="text-sm font-semibold text-slate-900">Classes &amp; Types</h3>
                      <div className="mt-3 space-y-2 text-xs">
                        {fileDetail.classes.map((cls) => (
                          <div
                            key={`${cls.name}:${cls.start_line}`}
                            className="rounded border border-slate-100 bg-slate-50 p-3"
                          >
                            <p className="font-mono font-semibold text-slate-900">
                              {cls.kind} {cls.name}{' '}
                              <span className="font-normal text-slate-500">
                                (lines {cls.start_line}–{cls.end_line}, {cls.method_count} methods)
                              </span>
                            </p>
                            {cls.bases.length > 0 && (
                              <p className="mt-1 text-slate-600">
                                Extends: {cls.bases.join(', ')}
                              </p>
                            )}
                            {cls.interfaces.length > 0 && (
                              <p className="mt-0.5 text-slate-600">
                                Implements: {cls.interfaces.join(', ')}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Imports */}
                  <div className="rounded-lg border border-slate-200 bg-white p-5">
                    <h3 className="text-sm font-semibold text-slate-900">
                      Imports
                      <InfoTip term="internal_vs_external" label="Internal vs external imports" />
                      <InfoTip term="resolution_heuristic" label="Import resolution" />
                    </h3>
                    {fileDetail.imports.length === 0 ? (
                      <p className="mt-2 text-xs text-slate-500">No imports in this file.</p>
                    ) : (
                      <div className="mt-3 space-y-3 text-xs">
                        {(['internal', 'external', 'unresolved'] as const).map((group) => {
                          const items = fileDetail.imports.filter(
                            (imp) => imp.classification === group
                          );
                          if (items.length === 0) return null;
                          return (
                            <div key={group}>
                              <p className="font-semibold capitalize text-slate-700">
                                {group} ({items.length})
                              </p>
                              <ul className="mt-1 space-y-1">
                                {items.map((imp, idx) => (
                                  <li
                                    key={`${imp.line}:${imp.module}:${idx}`}
                                    className="flex flex-wrap items-center gap-2 font-mono text-slate-700"
                                  >
                                    <span className="text-slate-400">L{imp.line}</span>
                                    <span>{imp.module || '.'}</span>
                                    {imp.target_path && (
                                      <Link
                                        to={`/repo/${repositoryId}/code?file=${encodeURIComponent(imp.target_path)}`}
                                        className="text-slate-900 underline hover:text-slate-600"
                                      >
                                        → {imp.target_path}
                                      </Link>
                                    )}
                                    {imp.package && (
                                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                                        {imp.package}
                                        {imp.external_category ? ` (${imp.external_category})` : ''}
                                      </span>
                                    )}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  );
}

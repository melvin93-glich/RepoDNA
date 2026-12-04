import { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  ApiClientError,
  fetchDependenciesGraph,
  fetchDependenciesSummary,
  fetchFileDependencies,
  fetchFileDependents,
} from '../api/client';
import { ErrorBanner } from '../components/ErrorBanner';
import { ExpiredAnalysisNotice } from '../components/ExpiredAnalysisNotice';
import { HowToReadPanel } from '../components/HowToReadPanel';
import { InfoTip } from '../components/InfoTip';
import { LoadingState } from '../components/LoadingState';
import { RepoTabBar } from '../components/RepoTabBar';
import { computeDagreLayout } from '../graph/layout';
import type {
  DependencyGraphResponse,
  DependencySummary,
  FileDependenciesResponse,
  FileDependentsResponse,
} from '../types/api';

const LANG_COLORS: Record<string, string> = {
  Python: '#2563eb',
  JavaScript: '#ca8a04',
  TypeScript: '#0284c7',
  Java: '#dc2626',
};

export function DependenciesPage() {
  const { repositoryId } = useParams<{ repositoryId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedFile = searchParams.get('file');

  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<DependencySummary | null>(null);
  const [graph, setGraph] = useState<DependencyGraphResponse | null>(null);

  const [includeIsolated, setIncludeIsolated] = useState(false);
  const [focusInput, setFocusInput] = useState('');
  const [focusPath, setFocusPath] = useState<string | null>(null);
  const [highlightedGroup, setHighlightedGroup] = useState<Set<string> | null>(null);

  const [fileDeps, setFileDeps] = useState<FileDependenciesResponse | null>(null);
  const [fileDepts, setFileDepts] = useState<FileDependentsResponse | null>(null);

  useEffect(() => {
    if (!repositoryId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setNotFound(false);

    Promise.all([
      fetchDependenciesSummary(repositoryId),
      fetchDependenciesGraph(repositoryId, { includeIsolated, focus: focusPath }),
    ])
      .then(([s, g]) => {
        if (cancelled) return;
        setSummary(s);
        setGraph(g);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.code === 'REPOSITORY_NOT_FOUND') {
          setNotFound(true);
        } else if (err instanceof ApiClientError) {
          setError(err.message);
        } else {
          setError('Failed to load dependency analysis.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [repositoryId, includeIsolated, focusPath]);

  useEffect(() => {
    if (!repositoryId || !selectedFile) {
      setFileDeps(null);
      setFileDepts(null);
      return;
    }
    let cancelled = false;
    Promise.all([
      fetchFileDependencies(repositoryId, selectedFile),
      fetchFileDependents(repositoryId, selectedFile),
    ])
      .then(([deps, depts]) => {
        if (cancelled) return;
        setFileDeps(deps);
        setFileDepts(depts);
      })
      .catch(() => {
        if (!cancelled) {
          setFileDeps(null);
          setFileDepts(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [repositoryId, selectedFile]);

  const directDepIds = useMemo(
    () => new Set(fileDeps?.items.map((i) => i.path) ?? []),
    [fileDeps]
  );
  const directDeptIds = useMemo(
    () => new Set(fileDepts?.items.map((i) => i.path) ?? []),
    [fileDepts]
  );

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!graph || graph.nodes.length === 0) {
      return { flowNodes: [] as Node[], flowEdges: [] as Edge[] };
    }
    const positions = computeDagreLayout(graph.nodes, graph.edges, 'LR');
    const hasSelection = Boolean(selectedFile) || Boolean(highlightedGroup);

    const nodes: Node[] = graph.nodes.map((n) => {
      const isSelected = n.id === selectedFile;
      const isDep = directDepIds.has(n.id);
      const isDept = directDeptIds.has(n.id);
      const inCycle = highlightedGroup?.has(n.id) ?? false;
      const dimmed = hasSelection && !isSelected && !isDep && !isDept && !inCycle;

      let borderColor = LANG_COLORS[n.language] || '#64748b';
      let bg = '#ffffff';
      if (isSelected) {
        borderColor = '#0f172a';
        bg = '#f1f5f9';
      } else if (isDep) {
        borderColor = '#059669';
        bg = '#ecfdf5';
      } else if (isDept) {
        borderColor = '#7c3aed';
        bg = '#f5f3ff';
      } else if (inCycle) {
        borderColor = '#e11d48';
        bg = '#fff1f2';
      }

      return {
        id: n.id,
        position: positions[n.id] || { x: 0, y: 0 },
        data: { label: n.label },
        style: {
          border: `2px solid ${borderColor}`,
          background: bg,
          borderRadius: 8,
          padding: '6px 10px',
          fontSize: 12,
          fontFamily: 'monospace',
          opacity: dimmed ? 0.28 : 1,
          width: 180,
        },
      };
    });

    const edges: Edge[] = graph.edges.map((e) => {
      const active =
        !selectedFile || e.source === selectedFile || e.target === selectedFile;
      return {
        id: `${e.source}->${e.target}`,
        source: e.source,
        target: e.target,
        markerEnd: { type: MarkerType.ArrowClosed },
        style: {
          stroke: active ? '#334155' : '#cbd5e1',
          strokeWidth: active ? 1.75 : 1,
          opacity: active ? 1 : 0.35,
        },
      };
    });

    return { flowNodes: nodes, flowEdges: edges };
  }, [graph, selectedFile, directDepIds, directDeptIds, highlightedGroup]);

  if (!repositoryId) return null;

  const selectFile = (path: string | null) => {
    setHighlightedGroup(null);
    if (path) {
      setSearchParams({ file: path });
    } else {
      setSearchParams({});
    }
  };

  return (
    <div>
      <RepoTabBar repositoryId={repositoryId} />
      <div className="mx-auto max-w-6xl space-y-5 px-4 py-6">
        <HowToReadPanel
          whatItDoes="Visualizes internal file-to-file imports as a directed graph and computes centrality and circular dependencies."
          howToUse="Click any node to highlight its direct dependencies (green) and dependents (purple), or use the focus search for large repos."
          whatResultsMean="An arrow from A to B means A imports B. High PageRank or dependent count indicates a foundational file."
          nextLinks={[
            { label: 'Overview →', to: `/repo/${repositoryId}` },
            { label: 'Code Analysis →', to: `/repo/${repositoryId}/code` },
          ]}
        />

        {loading && <LoadingState />}
        {notFound && <ExpiredAnalysisNotice />}
        {error && <ErrorBanner message={error} />}

        {!loading && !notFound && !error && summary && graph && (
          <>
            {/* Summary Strip */}
            <section className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-white p-4 text-xs sm:grid-cols-5">
              <div>
                <p className="text-slate-500">Source Files</p>
                <p className="text-base font-semibold">{summary.node_count}</p>
              </div>
              <div>
                <p className="text-slate-500">Internal Edges</p>
                <p className="text-base font-semibold">{summary.edge_count}</p>
              </div>
              <div>
                <p className="text-slate-500">Isolated Files</p>
                <p className="text-base font-semibold">{summary.isolated_file_count}</p>
              </div>
              <div>
                <p className="text-slate-500">
                  Circular Groups
                  <InfoTip term="circular_dependency" label="Circular dependency" />
                </p>
                <p className="text-base font-semibold">
                  {summary.circular_dependency_group_count}
                </p>
              </div>
              <div>
                <p className="text-slate-500">
                  External / Unresolved
                  <InfoTip term="internal_vs_external" label="Internal vs external" />
                </p>
                <p className="text-base font-semibold">
                  {summary.total_external_imports} / {summary.total_unresolved_imports}
                </p>
              </div>
            </section>

            {/* Controls & Legend */}
            <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs">
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-medium text-slate-700">
                  An arrow from A to B means A imports B (A depends on B).
                </span>
                <label className="flex items-center gap-1.5 text-slate-600">
                  <input
                    type="checkbox"
                    checked={includeIsolated}
                    onChange={(e) => setIncludeIsolated(e.target.checked)}
                  />
                  Show isolated files
                </label>
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setFocusPath(focusInput.trim() || null);
                }}
                className="flex items-center gap-2"
              >
                <input
                  type="text"
                  value={focusInput}
                  onChange={(e) => setFocusInput(e.target.value)}
                  placeholder="Focus file path..."
                  aria-label="Focus file path"
                  className="rounded border border-slate-300 px-2.5 py-1 text-xs"
                />
                <button
                  type="submit"
                  className="rounded bg-slate-900 px-3 py-1 text-xs font-medium text-white"
                >
                  Focus
                </button>
                {focusPath && (
                  <button
                    type="button"
                    onClick={() => {
                      setFocusInput('');
                      setFocusPath(null);
                    }}
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    Clear
                  </button>
                )}
              </form>
            </section>

            {graph.truncated && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
                Showing {graph.shown_nodes} of {graph.total_nodes} files (the most connected).
                Search or select a file to explore its neighbourhood.
              </div>
            )}

            {/* Graph + Right Detail Panel */}
            {graph.nodes.length === 0 ? (
              <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
                No internal dependencies were found between source files. This can be normal for
                small or single-file projects, or when the project uses import aliases RepoDNA
                cannot resolve.
              </div>
            ) : (
              <div className="grid gap-6 lg:grid-cols-12">
                <div className="h-[520px] rounded-lg border border-slate-200 bg-white lg:col-span-8">
                  <ReactFlow
                    nodes={flowNodes}
                    edges={flowEdges}
                    fitView
                    onlyRenderVisibleElements
                    onNodeClick={(_e, node) => selectFile(node.id)}
                    onPaneClick={() => selectFile(null)}
                  >
                    <Background />
                    <Controls />
                    <MiniMap />
                  </ReactFlow>
                </div>

                <aside className="space-y-4 rounded-lg border border-slate-200 bg-white p-4 text-xs lg:col-span-4">
                  {!selectedFile ? (
                    <p className="text-slate-500">
                      Click a node in the graph to inspect its dependencies and dependents.
                    </p>
                  ) : (
                    <>
                      <div>
                        <p className="font-mono font-semibold text-slate-900 break-all">
                          {selectedFile}
                        </p>
                        <Link
                          to={`/repo/${repositoryId}/code?file=${encodeURIComponent(selectedFile)}`}
                          className="mt-1 inline-block text-slate-900 underline hover:text-slate-600"
                        >
                          View code analysis →
                        </Link>
                      </div>

                      {fileDeps?.node && (
                        <div className="grid grid-cols-2 gap-2 rounded bg-slate-50 p-2.5">
                          <div>
                            <span className="text-slate-500">
                              Dependencies
                              <InfoTip term="dependency" label="Dependency" />
                            </span>
                            <p className="font-semibold">{fileDeps.node.dependency_count}</p>
                          </div>
                          <div>
                            <span className="text-slate-500">
                              Dependents
                              <InfoTip term="dependent" label="Dependent" />
                            </span>
                            <p className="font-semibold">{fileDeps.node.dependent_count}</p>
                          </div>
                          <div>
                            <span className="text-slate-500">
                              Centrality
                              <InfoTip term="degree_centrality" label="Degree centrality" />
                            </span>
                            <p className="font-semibold">{fileDeps.node.degree_centrality}</p>
                          </div>
                          <div>
                            <span className="text-slate-500">
                              PageRank
                              <InfoTip term="pagerank" label="PageRank" />
                            </span>
                            <p className="font-semibold">{fileDeps.node.pagerank}</p>
                          </div>
                        </div>
                      )}

                      <div>
                        <p className="font-semibold text-emerald-700">
                          Dependencies ({fileDeps?.items.length ?? 0})
                        </p>
                        <ul className="mt-1 max-h-32 space-y-1 overflow-y-auto">
                          {fileDeps?.items.map((item) => (
                            <li key={item.path}>
                              <button
                                type="button"
                                onClick={() => selectFile(item.path)}
                                className="font-mono text-left text-slate-800 underline hover:text-slate-600"
                              >
                                {item.path}
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>

                      <div>
                        <p className="font-semibold text-violet-700">
                          Dependents ({fileDepts?.items.length ?? 0})
                        </p>
                        <ul className="mt-1 max-h-32 space-y-1 overflow-y-auto">
                          {fileDepts?.items.map((item) => (
                            <li key={item.path}>
                              <button
                                type="button"
                                onClick={() => selectFile(item.path)}
                                className="font-mono text-left text-slate-800 underline hover:text-slate-600"
                              >
                                {item.path}
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </>
                  )}
                </aside>
              </div>
            )}

            {/* Accessible Rankings & Circular Groups */}
            <section className="grid gap-6 md:grid-cols-2">
              <div className="rounded-lg border border-slate-200 bg-white p-5">
                <h3 className="text-sm font-semibold text-slate-900">
                  Most Depended-On Files (List View)
                </h3>
                <ul className="mt-3 space-y-1.5 text-xs">
                  {summary.most_dependents.map((item) => (
                    <li key={item.path} className="flex justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => selectFile(item.path)}
                        className="truncate font-mono text-slate-800 underline hover:text-slate-600"
                      >
                        {item.path}
                      </button>
                      <span className="shrink-0 font-semibold">{item.value}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-5">
                <h3 className="text-sm font-semibold text-slate-900">
                  Circular Dependency Groups ({summary.circular_dependency_group_count})
                </h3>
                {summary.circular_dependency_groups.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">No circular dependencies detected.</p>
                ) : (
                  <ul className="mt-3 space-y-2 text-xs">
                    {summary.circular_dependency_groups.map((grp, i) => (
                      <li key={i}>
                        <button
                          type="button"
                          onClick={() => {
                            selectFile(null);
                            setHighlightedGroup(new Set(grp.files));
                          }}
                          className="rounded border border-rose-200 bg-rose-50 px-2.5 py-1 text-left text-rose-800 hover:bg-rose-100"
                        >
                          Group {i + 1} ({grp.size} files): {grp.files.slice(0, 3).join(', ')}
                          {grp.files.length > 3 ? '…' : ''}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}

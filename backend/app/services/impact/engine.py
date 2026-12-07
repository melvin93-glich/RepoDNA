from collections import deque

import networkx as nx

from app.schemas.impact import (
    AffectedFile,
    FileChange,
    GraphBasis,
    GraphBasisInfo,
    ImpactCounts,
    ImpactSection,
    ImportEvidenceItem,
    Notice,
)
from app.services.git_compare.diff import is_test_path
from app.services.snapshot import SnapshotAnalysis


def _pagerank_percentiles(G: nx.DiGraph) -> dict[str, float]:
    n = G.number_of_nodes()
    if n == 0:
        return {}
    prs = [float(G.nodes[node].get("pagerank", 0.0)) for node in G.nodes()]
    result: dict[str, float] = {}
    for node in G.nodes():
        val = float(G.nodes[node].get("pagerank", 0.0))
        le_count = sum(1 for p in prs if p <= val)
        result[node] = round(le_count / n, 4)
    return result


def compute_impact(
    changes: list[FileChange],
    target_snap: SnapshotAnalysis,
    base_snap: SnapshotAnalysis | None,
    max_depth: int = 3,
    max_affected_files: int = 500,
) -> tuple[ImpactSection, set[str]]:
    """Compute direct and indirect dependents using reverse BFS on G_t (and G_b for deleted files).

    Returns (ImpactSection, set_of_cycle_seed_paths).
    """
    G_t = target_snap.graph
    G_b = base_snap.graph if base_snap is not None else None

    graph_basis = GraphBasis(
        target=GraphBasisInfo(sha=target_snap.sha, source=target_snap.source),
        base=(
            GraphBasisInfo(sha=base_snap.sha, source=base_snap.source)
            if base_snap is not None
            else None
        ),
    )

    changed_paths = {c.path for c in changes}
    source_changes = [c for c in changes if c.category == "source"]
    non_source_changes = [c for c in changes if c.category != "source"]

    seeds_t: list[str] = []
    seeds_b_deleted: list[str] = []
    absent_from_graph: list[str] = []

    for c in source_changes:
        if c.status in ("added", "modified"):
            if G_t.has_node(c.path):
                seeds_t.append(c.path)
            else:
                absent_from_graph.append(c.path)
        elif c.status == "deleted":
            if G_b is not None and G_b.has_node(c.path):
                seeds_b_deleted.append(c.path)
            else:
                absent_from_graph.append(c.path)

    changed_analyzed = len(seeds_t) + len(seeds_b_deleted)
    notices: list[Notice] = []

    if non_source_changes:
        notices.append(
            Notice(
                code="non_source_files_not_analyzed",
                severity="info",
                message=f"{len(non_source_changes)} non-source file(s) changed and were not analyzed for dependency impact.",
                paths=[c.path for c in non_source_changes[:10]],
            )
        )

    if absent_from_graph:
        notices.append(
            Notice(
                code="files_absent_from_graph",
                severity="info",
                message=f"{len(absent_from_graph)} changed source file(s) are not in the dependency graph.",
                paths=absent_from_graph[:10],
            )
        )

    if changed_analyzed == 0:
        return (
            ImpactSection(
                status="not_applicable",
                reason="Only non-source files changed (or none are in the dependency graph); dependency impact is not applicable.",
                graph_basis=graph_basis,
                max_depth=max_depth,
                counts=ImpactCounts(changed_analyzed=0, direct=0, indirect=0, truncated=False),
                direct=[],
                indirect=[],
                notices=notices,
            ),
            set(),
        )

    if G_t.number_of_edges() == 0 and (G_b is None or G_b.number_of_edges() == 0):
        return (
            ImpactSection(
                status="ok",
                reason="Repository dependency graph has no internal edges.",
                graph_basis=graph_basis,
                max_depth=max_depth,
                counts=ImpactCounts(
                    changed_analyzed=changed_analyzed, direct=0, indirect=0, truncated=False
                ),
                direct=[],
                indirect=[],
                notices=notices,
            ),
            set(),
        )

    # Identify seeds in cycles (SCC >= 2) in G_t
    cycle_nodes: set[str] = set()
    for scc in nx.strongly_connected_components(G_t):
        if len(scc) >= 2:
            cycle_nodes.update(scc)
    cycle_seeds = {s for s in seeds_t if s in cycle_nodes}
    if cycle_seeds:
        notices.append(
            Notice(
                code="changed_files_in_cycle",
                severity="warning",
                message=f"{len(cycle_seeds)} changed file(s) belong to a circular dependency group.",
                paths=sorted(cycle_seeds)[:10],
            )
        )

    # Multi-source reverse BFS
    dist_map: dict[str, int] = {}
    reached_from_map: dict[str, list[str]] = {}
    chain_map: dict[str, list[str]] = {}
    deleted_sources_map: dict[str, list[str]] = {}

    queue: deque[tuple[str, int, str, list[str]]] = deque()

    # Seed from G_t
    for s in sorted(seeds_t):
        for pred in sorted(G_t.predecessors(s)):
            if pred in changed_paths:
                continue
            if pred not in dist_map:
                dist_map[pred] = 1
                reached_from_map[pred] = [s]
                chain_map[pred] = [s, pred]
                queue.append((pred, 1, s, [s, pred]))
            elif dist_map[pred] == 1 and s not in reached_from_map[pred] and len(reached_from_map[pred]) < 5:
                reached_from_map[pred].append(s)

    # Seed from deleted files in G_b
    deleted_with_deps: list[str] = []
    if G_b is not None:
        for d_file in sorted(seeds_b_deleted):
            had_dep = False
            for pred in sorted(G_b.predecessors(d_file)):
                if pred in changed_paths or not G_t.has_node(pred):
                    continue
                had_dep = True
                deleted_sources_map.setdefault(pred, []).append(d_file)
                if pred not in dist_map:
                    dist_map[pred] = 1
                    reached_from_map[pred] = [d_file]
                    chain_map[pred] = [d_file, pred]
                    queue.append((pred, 1, d_file, [d_file, pred]))
                elif (
                    dist_map[pred] == 1
                    and d_file not in reached_from_map[pred]
                    and len(reached_from_map[pred]) < 5
                ):
                    reached_from_map[pred].append(d_file)
            if had_dep:
                deleted_with_deps.append(d_file)

    if deleted_with_deps:
        notices.append(
            Notice(
                code="deleted_files_with_dependents",
                severity="warning",
                message=f"{len(deleted_with_deps)} deleted file(s) had dependents at the base commit.",
                paths=deleted_with_deps[:10],
            )
        )

    while queue:
        curr, d, seed, chain = queue.popleft()
        if d >= max_depth:
            continue
        for pred in sorted(G_t.predecessors(curr)):
            if pred in changed_paths:
                continue
            nd = d + 1
            if pred not in dist_map:
                dist_map[pred] = nd
                reached_from_map[pred] = [seed]
                new_chain = [*chain, pred]
                chain_map[pred] = new_chain
                queue.append((pred, nd, seed, new_chain))
            elif dist_map[pred] == nd and seed not in reached_from_map[pred] and len(reached_from_map[pred]) < 5:
                reached_from_map[pred].append(seed)

    pct_map = _pagerank_percentiles(G_t)
    affected_items: list[AffectedFile] = []

    for path, dist in dist_map.items():
        node_data = G_t.nodes[path]
        lang = str(node_data.get("language", "Unknown"))
        deps_cnt = int(node_data.get("dependent_count", G_t.in_degree(path)))
        pct = pct_map.get(path, 0.0)
        del_files = sorted(set(deleted_sources_map.get(path, [])))
        imports_del = len(del_files) > 0

        evidence: list[ImportEvidenceItem] = []
        if dist == 1:
            for rf in reached_from_map[path]:
                if G_t.has_edge(path, rf):
                    lines = list(G_t.edges[path, rf].get("import_lines", []))
                    evidence.append(ImportEvidenceItem(changed_file=rf, import_lines=lines))

        if imports_del:
            reason = f"Imported deleted file(s) {', '.join(del_files)} at the base commit."
        elif dist == 1 and evidence:
            first_ev = evidence[0]
            line_str = f" (line {first_ev.import_lines[0]})" if first_ev.import_lines else ""
            reason = f"Imports {first_ev.changed_file}{line_str}."
        else:
            reason = f"Indirectly depends on {reached_from_map[path][0]} via {dist} hop(s)."

        affected_items.append(
            AffectedFile(
                path=path,
                language=lang,
                impact_level="direct" if dist == 1 else "indirect",
                distance=dist,
                reached_from=reached_from_map[path],
                path_chain=chain_map[path],
                import_evidence=evidence,
                imports_deleted_file=imports_del,
                deleted_files=del_files,
                is_test_file=is_test_path(path),
                in_cycle=path in cycle_nodes,
                dependents_count=deps_cnt,
                pagerank_percentile=pct,
                reason=reason,
            )
        )

    # Sort: direct before indirect, distance asc, dependents_count desc, path asc
    affected_items.sort(
        key=lambda x: (0 if x.impact_level == "direct" else 1, x.distance, -x.dependents_count, x.path)
    )

    truncated = len(affected_items) > max_affected_files
    capped = affected_items[:max_affected_files]

    direct_list = [a for a in capped if a.impact_level == "direct"]
    indirect_list = [a for a in capped if a.impact_level == "indirect"]

    if G_t.number_of_nodes() >= 20 and len(affected_items) > 0.25 * G_t.number_of_nodes():
        notices.append(
            Notice(
                code="broad_impact",
                severity="warning",
                message=f"Affected files ({len(affected_items)}) exceed 25% of graph files ({G_t.number_of_nodes()}).",
            )
        )

    return (
        ImpactSection(
            status="ok",
            graph_basis=graph_basis,
            max_depth=max_depth,
            counts=ImpactCounts(
                changed_analyzed=changed_analyzed,
                direct=len(direct_list),
                indirect=len(indirect_list),
                truncated=truncated,
            ),
            direct=direct_list,
            indirect=indirect_list,
            notices=notices,
        ),
        cycle_seeds,
    )

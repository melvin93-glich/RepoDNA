import posixpath
from collections import defaultdict

import networkx as nx

from app.schemas.code import FileCodeAnalysis
from app.schemas.dependencies import (
    CircularDependencyGroup,
    DependencyEdge,
    DependencyNode,
    DependencyRankItem,
    DependencySummary,
    ExternalPackageStat,
    ResolvedImportRecord,
)

_DEFINITIONS: dict[str, str] = {
    "edge_direction": "Edge A -> B means file A imports internal file B (A depends on B; B has A as a dependent).",
    "dependency_count": "Out-degree: number of distinct internal files this file imports.",
    "dependent_count": "In-degree: number of distinct internal files that import this file.",
    "degree_centrality": "(in_degree + out_degree) / (n - 1) on the directed graph (0.0 if n < 2).",
    "pagerank": "nx.pagerank(G, alpha=0.85) on the A -> B graph; relative score summing to 1.0 across all nodes.",
    "highly_connected": "Appears in the top-N ranking by total degree (dependency_count + dependent_count).",
}


def build_dependency_graph(
    files: list[FileCodeAnalysis],
    records_by_file: dict[str, list[ResolvedImportRecord]],
    warnings: list[str],
    top_n: int = 10,
) -> tuple[list[DependencyNode], list[DependencyEdge], DependencySummary]:
    G = nx.DiGraph()
    lang_by_path: dict[str, str] = {}

    for f in files:
        lang_by_path[f.path] = f.language
        G.add_node(f.path, language=f.language)

    edge_lines: dict[tuple[str, str], list[int]] = defaultdict(list)
    total_internal = 0
    total_external = 0
    total_unresolved = 0

    ext_files: dict[tuple[str, str | None], set[str]] = defaultdict(set)
    ext_counts: dict[tuple[str, str | None], int] = defaultdict(int)

    for src_path, recs in records_by_file.items():
        for rec in recs:
            if rec.classification == "internal" and rec.target_path:
                total_internal += 1
                if rec.target_path != src_path and G.has_node(rec.target_path):
                    edge_lines[(src_path, rec.target_path)].append(rec.line)
            elif rec.classification == "external" and rec.package:
                total_external += 1
                key = (rec.package, rec.external_category)
                ext_files[key].add(src_path)
                ext_counts[key] += 1
            elif rec.classification == "unresolved":
                total_unresolved += 1

    edges: list[DependencyEdge] = []
    for (src, tgt), lines in sorted(edge_lines.items()):
        unique_lines = sorted(set(lines))
        G.add_edge(src, tgt, import_count=len(lines), import_lines=unique_lines)
        edges.append(
            DependencyEdge(
                source=src,
                target=tgt,
                import_count=len(lines),
                import_lines=unique_lines,
            )
        )

    n = G.number_of_nodes()
    e = G.number_of_edges()

    if n >= 2:
        deg_cent = nx.degree_centrality(G)
    else:
        deg_cent = {node: 0.0 for node in G.nodes()}

    if n > 0:
        pr = nx.pagerank(G, alpha=0.85)
    else:
        pr = {}

    nodes: list[DependencyNode] = []
    isolated_count = 0
    for node_id in sorted(G.nodes()):
        out_deg = int(G.out_degree(node_id))
        in_deg = int(G.in_degree(node_id))
        if out_deg == 0 and in_deg == 0:
            isolated_count += 1
        nodes.append(
            DependencyNode(
                id=node_id,
                label=posixpath.basename(node_id),
                directory=posixpath.dirname(node_id) or ".",
                language=lang_by_path.get(node_id, "Unknown"),
                dependency_count=out_deg,
                dependent_count=in_deg,
                degree_centrality=round(float(deg_cent.get(node_id, 0.0)), 6),
                pagerank=round(float(pr.get(node_id, 0.0)), 6),
            )
        )

    wcc = nx.number_weakly_connected_components(G) if n > 0 else 0
    density = round(float(nx.density(G)), 6) if n > 1 else 0.0

    sccs = [sorted(c) for c in nx.strongly_connected_components(G) if len(c) >= 2]
    sccs.sort(key=lambda g: (-len(g), g[0]))
    circular_groups = [
        CircularDependencyGroup(size=len(g), files=g[:20]) for g in sccs[:10]
    ]

    top_external = [
        ExternalPackageStat(
            package=pkg,
            category=cat,  # type: ignore[arg-type]
            importing_file_count=len(fset),
            import_count=ext_counts[(pkg, cat)],
        )
        for (pkg, cat), fset in sorted(
            ext_files.items(),
            key=lambda item: (-len(item[1]), -ext_counts[item[0]], item[0][0]),
        )[:15]
    ]

    most_dependents = [
        DependencyRankItem(path=nd.id, language=nd.language, value=float(nd.dependent_count))
        for nd in sorted(nodes, key=lambda x: (-x.dependent_count, x.id))[:top_n]
    ]
    most_dependencies = [
        DependencyRankItem(path=nd.id, language=nd.language, value=float(nd.dependency_count))
        for nd in sorted(nodes, key=lambda x: (-x.dependency_count, x.id))[:top_n]
    ]
    highest_dc = [
        DependencyRankItem(path=nd.id, language=nd.language, value=nd.degree_centrality)
        for nd in sorted(nodes, key=lambda x: (-x.degree_centrality, x.id))[:top_n]
    ]
    highest_pr = [
        DependencyRankItem(path=nd.id, language=nd.language, value=nd.pagerank)
        for nd in sorted(nodes, key=lambda x: (-x.pagerank, x.id))[:top_n]
    ]

    summary = DependencySummary(
        node_count=n,
        edge_count=e,
        isolated_file_count=isolated_count,
        weakly_connected_components=wcc,
        density=density,
        circular_dependency_group_count=len(sccs),
        circular_dependency_groups=circular_groups,
        total_internal_imports=total_internal,
        total_external_imports=total_external,
        total_unresolved_imports=total_unresolved,
        top_external_packages=top_external,
        most_dependents=most_dependents,
        most_dependencies=most_dependencies,
        highest_degree_centrality=highest_dc,
        highest_pagerank=highest_pr,
        warnings=warnings,
        definitions=dict(_DEFINITIONS),
    )
    return nodes, edges, summary

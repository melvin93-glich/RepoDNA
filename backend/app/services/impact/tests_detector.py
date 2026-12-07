import networkx as nx

from app.schemas.impact import AffectedFile, FileChange, TestGuidanceSection, TestTarget
from app.services.git_compare.diff import is_test_path


def detect_test_guidance(
    all_repo_paths: set[str],
    changes: list[FileChange],
    direct_affected: list[AffectedFile],
    indirect_affected: list[AffectedFile],
    G_t: nx.DiGraph | None,
) -> tuple[TestGuidanceSection, float | None, int]:
    """Detect test files and build test-target recommendations.

    Returns (TestGuidanceSection, untested_fraction_or_None, detected_test_count).
    """
    detected_tests = sorted(p for p in all_repo_paths if is_test_path(p))
    test_set = set(detected_tests)
    test_count = len(detected_tests)

    changed_source = [
        c.path for c in changes if c.category == "source" and c.status in ("added", "modified")
    ]
    direct_paths = {a.path for a in direct_affected}

    targets: list[TestTarget] = []
    seen_targets: set[tuple[str, str]] = set()
    tested_changed_sources: set[str] = set()

    if G_t is not None and test_count > 0:
        # 1. Existing tests that directly import a changed source file or direct-impact file
        for t_path in detected_tests:
            if not G_t.has_node(t_path):
                continue
            imported_changed = [s for s in changed_source if G_t.has_edge(t_path, s)]
            for s in imported_changed:
                tested_changed_sources.add(s)
            imported_direct = [d for d in direct_paths if G_t.has_edge(t_path, d)]
            related = sorted(set(imported_changed + imported_direct))
            if related and len(targets) < 20:
                key = ("existing_test_to_run", t_path)
                if key not in seen_targets:
                    seen_targets.add(key)
                    if imported_changed:
                        reason = f"Imports changed file {imported_changed[0]}; consider running."
                    else:
                        reason = f"Imports direct-impact file {imported_direct[0]}; consider running."
                    targets.append(
                        TestTarget(
                            path=t_path,
                            kind="existing_test_to_run",
                            reason=reason,
                            related_changed_files=related[:5],
                        )
                    )

    # 2. Changed source files without a detected importing test
    if test_count > 0 and changed_source:
        for s_path in changed_source:
            if s_path not in tested_changed_sources and len(targets) < 20:
                key = ("changed_source_without_detected_test", s_path)
                if key not in seen_targets:
                    seen_targets.add(key)
                    targets.append(
                        TestTarget(
                            path=s_path,
                            kind="changed_source_without_detected_test",
                            reason="No test file importing it was detected; this does not prove it is untested.",
                            related_changed_files=[s_path],
                        )
                    )

    # 3. High-importance affected non-test files
    non_test_affected = [
        a for a in [*direct_affected, *indirect_affected] if a.path not in test_set and not a.is_test_file
    ]
    non_test_affected.sort(key=lambda a: (-a.pagerank_percentile, -a.dependents_count, a.path))
    for aff in non_test_affected:
        if len(targets) >= 20:
            break
        key = ("high_importance_affected_file", aff.path)
        if key not in seen_targets:
            seen_targets.add(key)
            targets.append(
                TestTarget(
                    path=aff.path,
                    kind="high_importance_affected_file",
                    reason="Widely imported; review or test behaviour that depends on the changed code.",
                    related_changed_files=aff.reached_from[:5],
                )
            )

    untested_fraction: float | None = None
    if test_count > 0 and changed_source:
        untested_count = sum(1 for s in changed_source if s not in tested_changed_sources)
        untested_fraction = round(untested_count / len(changed_source), 4)

    return (
        TestGuidanceSection(
            status="ok",
            test_files_detected=test_count,
            detection_method="Heuristic path/name pattern matching + direct import edges in the target dependency graph.",
            targets=targets[:20],
            disclaimer="RepoDNA did not execute any tests or measure code coverage.",
        ),
        untested_fraction,
        test_count,
    )

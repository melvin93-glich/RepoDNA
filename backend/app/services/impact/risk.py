import math
from dataclasses import dataclass
from typing import Literal

from app.schemas.impact import RiskAssessment, RiskFactor, RiskThresholds


@dataclass(frozen=True)
class RiskConfig:
    weight_change_size: int = 20
    sat_change_size: int = 2000
    weight_files_changed: int = 10
    sat_files_changed: int = 50
    weight_direct_dependents: int = 20
    sat_direct_dependents: int = 25
    weight_indirect_dependents: int = 10
    sat_indirect_dependents: int = 100
    weight_changed_complexity: int = 15
    cap_complexity: int = 30
    weight_dependency_importance: int = 15
    min_graph_nodes_for_importance: int = 10
    weight_test_linkage: int = 10
    medium_from: int = 30
    high_from: int = 60


RISK_CONFIG = RiskConfig()


def _log_norm(x: float | int, saturation: int) -> float:
    if x <= 0:
        return 0.0
    return min(1.0, math.log(1.0 + x) / math.log(1.0 + saturation))


def _categorize(score: float, cfg: RiskConfig) -> Literal["Low", "Medium", "High"]:
    if score < cfg.medium_from:
        return "Low"
    if score < cfg.high_from:
        return "Medium"
    return "High"


def compute_risk(
    *,
    change_lines: int | None,
    files_changed: int | None,
    direct_dependents: int | None,
    indirect_dependents: int | None,
    max_touched_complexity: int | None,
    max_pagerank_percentile: float | None,
    graph_node_count: int,
    untested_fraction: float | None,
    test_files_detected: int,
    cfg: RiskConfig = RISK_CONFIG,
) -> RiskAssessment:
    factors: list[RiskFactor] = []

    # 1. change_size
    if change_lines is not None:
        n = _log_norm(change_lines, cfg.sat_change_size)
        pts = cfg.weight_change_size * n
        factors.append(
            RiskFactor(
                id="change_size",
                label="Change Size",
                weight=cfg.weight_change_size,
                available=True,
                raw_value=change_lines,
                raw_unit="lines",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"{change_lines} added/deleted lines (log-saturated at {cfg.sat_change_size}).",
            )
        )
    else:
        factors.append(
            RiskFactor(
                id="change_size",
                label="Change Size",
                weight=cfg.weight_change_size,
                available=False,
                explanation="No non-ignored, non-binary line changes.",
            )
        )

    # 2. files_changed
    if files_changed is not None:
        n = _log_norm(files_changed, cfg.sat_files_changed)
        pts = cfg.weight_files_changed * n
        factors.append(
            RiskFactor(
                id="files_changed",
                label="Files Changed",
                weight=cfg.weight_files_changed,
                available=True,
                raw_value=files_changed,
                raw_unit="files",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"{files_changed} non-ignored file(s) changed (log-saturated at {cfg.sat_files_changed}).",
            )
        )
    else:
        factors.append(
            RiskFactor(
                id="files_changed",
                label="Files Changed",
                weight=cfg.weight_files_changed,
                available=False,
                explanation="No non-ignored files changed.",
            )
        )

    # 3. direct_dependents
    if direct_dependents is not None:
        n = _log_norm(direct_dependents, cfg.sat_direct_dependents)
        pts = cfg.weight_direct_dependents * n
        factors.append(
            RiskFactor(
                id="direct_dependents",
                label="Direct Dependents",
                weight=cfg.weight_direct_dependents,
                available=True,
                raw_value=direct_dependents,
                raw_unit="files",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"{direct_dependents} direct dependent file(s) import changed files.",
            )
        )
    else:
        factors.append(
            RiskFactor(
                id="direct_dependents",
                label="Direct Dependents",
                weight=cfg.weight_direct_dependents,
                available=False,
                explanation="Dependency impact is unavailable.",
            )
        )

    # 4. indirect_dependents
    if indirect_dependents is not None:
        n = _log_norm(indirect_dependents, cfg.sat_indirect_dependents)
        pts = cfg.weight_indirect_dependents * n
        factors.append(
            RiskFactor(
                id="indirect_dependents",
                label="Indirect Dependents",
                weight=cfg.weight_indirect_dependents,
                available=True,
                raw_value=indirect_dependents,
                raw_unit="files",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"{indirect_dependents} indirect dependent file(s) reached within depth limit.",
            )
        )
    else:
        factors.append(
            RiskFactor(
                id="indirect_dependents",
                label="Indirect Dependents",
                weight=cfg.weight_indirect_dependents,
                available=False,
                explanation="Dependency impact is unavailable.",
            )
        )

    # 5. changed_complexity
    if max_touched_complexity is not None:
        n = min(1.0, max_touched_complexity / cfg.cap_complexity)
        pts = cfg.weight_changed_complexity * n
        factors.append(
            RiskFactor(
                id="changed_complexity",
                label="Changed Function Complexity",
                weight=cfg.weight_changed_complexity,
                available=True,
                raw_value=max_touched_complexity,
                raw_unit="cyclomatic",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"Max cyclomatic complexity among touched functions is {max_touched_complexity} (capped at {cfg.cap_complexity}).",
            )
        )
    else:
        factors.append(
            RiskFactor(
                id="changed_complexity",
                label="Changed Function Complexity",
                weight=cfg.weight_changed_complexity,
                available=False,
                explanation="Unavailable (no touched functions or diff hunks unavailable).",
            )
        )

    # 6. dependency_importance
    if (
        max_pagerank_percentile is not None
        and graph_node_count >= cfg.min_graph_nodes_for_importance
    ):
        n = min(1.0, max(0.0, max_pagerank_percentile))
        pts = cfg.weight_dependency_importance * n
        factors.append(
            RiskFactor(
                id="dependency_importance",
                label="Dependency Importance",
                weight=cfg.weight_dependency_importance,
                available=True,
                raw_value=round(max_pagerank_percentile, 4),
                raw_unit="percentile",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"Max PageRank percentile among changed source files is {max_pagerank_percentile:.2f}.",
            )
        )
    else:
        reason = (
            f"Graph has fewer than {cfg.min_graph_nodes_for_importance} files."
            if graph_node_count < cfg.min_graph_nodes_for_importance
            else "No changed source files in the dependency graph."
        )
        factors.append(
            RiskFactor(
                id="dependency_importance",
                label="Dependency Importance",
                weight=cfg.weight_dependency_importance,
                available=False,
                explanation=f"Unavailable ({reason})",
            )
        )

    # 7. test_linkage
    if untested_fraction is not None and test_files_detected > 0:
        n = min(1.0, max(0.0, untested_fraction))
        pts = cfg.weight_test_linkage * n
        factors.append(
            RiskFactor(
                id="test_linkage",
                label="Test Linkage",
                weight=cfg.weight_test_linkage,
                available=True,
                raw_value=round(untested_fraction * 100, 1),
                raw_unit="% without detected importing test",
                normalized=round(n, 4),
                points=round(pts, 2),
                explanation=f"{untested_fraction * 100:.1f}% of changed source files have no detected test importing them.",
            )
        )
    else:
        reason = (
            "No tests detected, so this cannot be assessed; this does not mean there are no tests."
            if test_files_detected == 0
            else "No changed source files to assess."
        )
        factors.append(
            RiskFactor(
                id="test_linkage",
                label="Test Linkage",
                weight=cfg.weight_test_linkage,
                available=False,
                explanation=reason,
            )
        )

    available_factors = [f for f in factors if f.available]
    available_weight = sum(f.weight for f in available_factors)
    total_weight = (
        cfg.weight_change_size
        + cfg.weight_files_changed
        + cfg.weight_direct_dependents
        + cfg.weight_indirect_dependents
        + cfg.weight_changed_complexity
        + cfg.weight_dependency_importance
        + cfg.weight_test_linkage
    )

    formula_text = (
        "score = 100 * sum(weight * normalized) / sum(available_weights); "
        "norm(x, S) = min(1, ln(1+x)/ln(1+S)); "
        "RepoDNA heuristic thresholds: Low < 30, Medium 30 to < 60, High >= 60 (not an industry standard)."
    )
    disclaimer = (
        "A heuristic estimate of change risk from measurable signals. "
        "It does not predict or detect bugs, and tests were not executed."
    )
    limitations = [
        "Risk factors are not statistically independent (e.g., direct dependents and PageRank importance overlap).",
        "Weights and thresholds are RepoDNA's own heuristic, not validated against historical defect data.",
        "No tests are executed and no runtime coverage is measured.",
    ]

    if available_weight == 0:
        return RiskAssessment(
            status="not_applicable",
            reason="No risk factors are available for this comparison.",
            score=None,
            category=None,
            thresholds=RiskThresholds(medium_from=cfg.medium_from, high_from=cfg.high_from),
            data_completeness=0.0,
            factors=factors,
            formula_text=formula_text,
            disclaimer=disclaimer,
            limitations=limitations,
        )

    total_points = sum((f.points or 0.0) for f in available_factors)
    score = round(100.0 * total_points / available_weight, 1)
    completeness = round(available_weight / total_weight, 2)

    return RiskAssessment(
        status="ok",
        score=score,
        category=_categorize(score, cfg),
        thresholds=RiskThresholds(medium_from=cfg.medium_from, high_from=cfg.high_from),
        data_completeness=completeness,
        factors=factors,
        formula_text=formula_text,
        disclaimer=disclaimer,
        limitations=limitations,
    )

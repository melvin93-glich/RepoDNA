from app.services.impact.risk import RISK_CONFIG, compute_risk


def test_risk_config_weights_sum_to_100() -> None:
    total = (
        RISK_CONFIG.weight_change_size
        + RISK_CONFIG.weight_files_changed
        + RISK_CONFIG.weight_direct_dependents
        + RISK_CONFIG.weight_indirect_dependents
        + RISK_CONFIG.weight_changed_complexity
        + RISK_CONFIG.weight_dependency_importance
        + RISK_CONFIG.weight_test_linkage
    )
    assert total == 100


def test_risk_hand_verified_example() -> None:
    res = compute_risk(
        change_lines=100,
        files_changed=3,
        direct_dependents=5,
        indirect_dependents=0,
        max_touched_complexity=12,
        max_pagerank_percentile=None,
        graph_node_count=5,
        untested_fraction=None,
        test_files_detected=0,
    )
    assert res.status == "ok"
    assert res.data_completeness == 0.75
    assert res.score is not None
    assert abs(res.score - 43.6) <= 0.1
    assert res.category == "Medium"


def test_risk_not_applicable_when_no_factors() -> None:
    res = compute_risk(
        change_lines=None,
        files_changed=None,
        direct_dependents=None,
        indirect_dependents=None,
        max_touched_complexity=None,
        max_pagerank_percentile=None,
        graph_node_count=0,
        untested_fraction=None,
        test_files_detected=0,
    )
    assert res.status == "not_applicable"
    assert res.score is None
    assert res.category is None

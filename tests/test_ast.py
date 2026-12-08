import pytest

from app.ast_guard.analysis import AnalysisLimit, analyse, candidates
from app.catalog import catalog


@pytest.mark.parametrize(("problem_id", "rule"), [
    ("array-boundary", "array.exclusive-stop"),
    ("binary-search", "binary.closed-interval"),
    ("nested-loops", "nested.counter-scope"),
    ("recursion", "recursion.zero-base"),
])
def test_candidate_positions_and_evidence_contract(problem_id, rule):
    problem = catalog[problem_id]
    result = candidates(analyse(problem.starter_code), problem.id, problem.function_name)
    assert result[0].rule_id == rule
    assert result[0].line >= 2
    assert result[0].column >= 1
    assert result[0].case_ids


def test_fingerprint_ignores_comments_and_layout():
    assert analyse("return_value = 1\n").fingerprint == analyse("# a note\n\nreturn_value=1\n").fingerprint
    assert analyse("return_value = 1\n").fingerprint != analyse("return_value = 2\n").fingerprint


def test_node_and_utf8_byte_caps():
    with pytest.raises(AnalysisLimit):
        analyse("a = 1\n" * 500)
    with pytest.raises(AnalysisLimit):
        analyse("#" + "字" * 6000)

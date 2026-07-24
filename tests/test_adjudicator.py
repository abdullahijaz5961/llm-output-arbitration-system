from arbitrator.adjudicator import DeterministicAdjudicator
from arbitrator.config import Settings
from arbitrator.models import Critique, Dimension, Issue, Severity


def test_critical_issue_rejects_output(tmp_path):
    critiques = [
        Critique(dimension=Dimension.FACTUAL_ACCURACY, score=1, issues=[Issue(quote="x", problem="false", severity=Severity.CRITICAL, recommendation="fix")], confidence=.95, rationale="bad"),
        Critique(dimension=Dimension.LOGICAL_CONSISTENCY, score=4, confidence=.8, rationale="mostly sound"),
        Critique(dimension=Dimension.COMPLETENESS, score=4, confidence=.8, rationale="mostly complete"),
    ]
    verdict = DeterministicAdjudicator(Settings(database_path=tmp_path/"db.sqlite", trace_dir=tmp_path/"traces")).decide(critiques, "x")
    assert verdict.status.value == "reject"
    assert verdict.issues

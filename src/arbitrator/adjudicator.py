from __future__ import annotations

import math
import re
import statistics
from collections import defaultdict

from .config import Settings
from .models import (
    Critique,
    Dimension,
    MergedIssue,
    Severity,
    Verdict,
    VerdictStatus,
)


DIMENSION_WEIGHT = {
    Dimension.FACTUAL_ACCURACY: 0.40,
    Dimension.LOGICAL_CONSISTENCY: 0.30,
    Dimension.COMPLETENESS: 0.30,
}
SEVERITY_RANK = {Severity.LOW: 1, Severity.MEDIUM: 2, Severity.HIGH: 3, Severity.CRITICAL: 4}


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\b[a-zA-Z]{4,}\b", text.lower()))


def _similar(a: str, b: str) -> float:
    left, right = _tokens(a), _tokens(b)
    if not left or not right:
        return 0
    return len(left & right) / len(left | right)


class DeterministicAdjudicator:
    def __init__(self, settings: Settings):
        self.settings = settings

    def decide(self, critiques: list[Critique], output: str) -> Verdict:
        if len(critiques) != 3:
            raise ValueError("Arbitration requires exactly three critic assessments.")

        weighted_score = sum(c.score * 20 * DIMENSION_WEIGHT[c.dimension] for c in critiques)
        score_values = [c.score for c in critiques]
        disagreement = (statistics.pstdev(score_values) / 2.0) if len(score_values) > 1 else 0
        agreement = max(0.0, min(1.0, 1.0 - disagreement))
        mean_confidence = statistics.fmean(c.confidence for c in critiques)
        confidence = max(0.0, min(1.0, mean_confidence * (0.65 + 0.35 * agreement)))

        merged: list[dict] = []
        for critique in critiques:
            for issue in critique.issues:
                match = next(
                    (
                        item
                        for item in merged
                        if _similar(item["problem"], issue.problem) >= 0.36
                        or _similar(item["quote"], issue.quote) >= 0.55
                    ),
                    None,
                )
                if match:
                    match["dimensions"].add(critique.dimension)
                    match["confidence"].append(critique.confidence)
                    match["evidence"].extend(issue.evidence)
                    if SEVERITY_RANK[issue.severity] > SEVERITY_RANK[match["severity"]]:
                        match["severity"] = issue.severity
                    if len(issue.recommendation) > len(match["recommendation"]):
                        match["recommendation"] = issue.recommendation
                else:
                    merged.append(
                        {
                            "quote": issue.quote,
                            "problem": issue.problem,
                            "severity": issue.severity,
                            "recommendation": issue.recommendation,
                            "dimensions": {critique.dimension},
                            "confidence": [critique.confidence],
                            "evidence": list(issue.evidence),
                        }
                    )

        issues = [
            MergedIssue(
                quote=item["quote"],
                problem=item["problem"],
                severity=item["severity"],
                recommendation=item["recommendation"],
                dimensions=sorted(item["dimensions"], key=lambda d: d.value),
                critic_confidence=statistics.fmean(item["confidence"]),
                evidence=sorted(set(item["evidence"])),
            )
            for item in merged
        ]
        issues.sort(key=lambda issue: SEVERITY_RANK[issue.severity], reverse=True)

        has_critical = any(issue.severity == Severity.CRITICAL for issue in issues)
        has_high = any(issue.severity == Severity.HIGH for issue in issues)
        if has_critical or weighted_score < self.settings.reject_score:
            status = VerdictStatus.REJECT
        elif has_high or weighted_score < self.settings.review_score or confidence < self.settings.minimum_confidence:
            status = VerdictStatus.REVIEW
        else:
            status = VerdictStatus.CLEAN

        validated_claims = []
        if not any(c.issues for c in critiques):
            validated_claims.append("No critic identified a material accuracy, logic, or completeness issue.")
        elif not next(c for c in critiques if c.dimension == Dimension.FACTUAL_ACCURACY).issues:
            validated_claims.append("The factual critic found no specific factual error.")

        callouts = [issue.recommendation for issue in issues[:8]]
        if not callouts:
            callouts = ["No correction is required based on the available prompt and context."]

        summary = {
            VerdictStatus.CLEAN: "The critics found no material defect requiring intervention.",
            VerdictStatus.REVIEW: "The output contains concerns that should be reviewed before use.",
            VerdictStatus.REJECT: "The output contains a critical error or an unacceptable quality score.",
        }[status]
        return Verdict(
            status=status,
            overall_score=round(weighted_score, 2),
            confidence=round(confidence, 4),
            agreement_score=round(agreement, 4),
            summary=summary,
            issues=issues,
            validated_claims=validated_claims,
            actionable_callouts=callouts,
        )

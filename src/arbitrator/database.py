from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from .models import Analytics, ArbitrationResponse


class ArbitrationDatabase:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS arbitrations(
                arbitration_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL,
                overall_score REAL NOT NULL,
                confidence REAL NOT NULL,
                agreement_score REAL NOT NULL,
                elapsed_ms REAL NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS critiques(
                arbitration_id TEXT NOT NULL,
                dimension TEXT NOT NULL,
                score INTEGER NOT NULL,
                confidence REAL NOT NULL,
                issue_count INTEGER NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS issues(
                arbitration_id TEXT NOT NULL,
                dimension TEXT NOT NULL,
                severity TEXT NOT NULL,
                problem TEXT NOT NULL
            );
            """)

    def connect(self):
        return sqlite3.connect(self.path)

    def save(self, response: ArbitrationResponse) -> None:
        with self.connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO arbitrations VALUES(?,?,?,?,?,?,?,?)",
                (
                    response.arbitration_id,
                    response.created_at.isoformat(),
                    response.verdict.status.value,
                    response.verdict.overall_score,
                    response.verdict.confidence,
                    response.verdict.agreement_score,
                    response.elapsed_ms,
                    response.model_dump_json(),
                ),
            )
            con.execute("DELETE FROM critiques WHERE arbitration_id=?", (response.arbitration_id,))
            con.execute("DELETE FROM issues WHERE arbitration_id=?", (response.arbitration_id,))
            for critique in response.critiques:
                con.execute(
                    "INSERT INTO critiques VALUES(?,?,?,?,?,?,?)",
                    (
                        response.arbitration_id,
                        critique.dimension.value,
                        critique.score,
                        critique.confidence,
                        len(critique.issues),
                        critique.provider,
                        critique.model,
                    ),
                )
                for issue in critique.issues:
                    con.execute(
                        "INSERT INTO issues VALUES(?,?,?,?)",
                        (response.arbitration_id, critique.dimension.value, issue.severity.value, issue.problem),
                    )

    def get(self, arbitration_id: str) -> ArbitrationResponse | None:
        with self.connect() as con:
            row = con.execute("SELECT payload FROM arbitrations WHERE arbitration_id=?", (arbitration_id,)).fetchone()
        return ArbitrationResponse.model_validate_json(row[0]) if row else None

    def list(self, limit: int = 50, offset: int = 0) -> list[ArbitrationResponse]:
        with self.connect() as con:
            rows = con.execute(
                "SELECT payload FROM arbitrations ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [ArbitrationResponse.model_validate_json(row[0]) for row in rows]

    def analytics(self) -> Analytics:
        with self.connect() as con:
            total, avg_score, avg_confidence, clean, review, reject, avg_agreement = con.execute(
                "SELECT COUNT(*), COALESCE(AVG(overall_score),0), COALESCE(AVG(confidence),0), "
                "COALESCE(SUM(CASE WHEN status='clean' THEN 1 ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN status='review' THEN 1 ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN status='reject' THEN 1 ELSE 0 END),0), "
                "COALESCE(AVG(agreement_score),0) FROM arbitrations"
            ).fetchone()
            critic_rows = con.execute(
                "SELECT dimension, SUM(issue_count), AVG(score) FROM critiques GROUP BY dimension"
            ).fetchall()
            severity_rows = con.execute("SELECT severity, COUNT(*) FROM issues GROUP BY severity").fetchall()
            issue_rows = con.execute("SELECT problem, COUNT(*) c FROM issues GROUP BY problem ORDER BY c DESC LIMIT 10").fetchall()
            payload_rows = con.execute("SELECT payload FROM arbitrations").fetchall()

        overrule_counts: dict[str, list[int]] = {
            "accuracy": [0, 0],
            "logic": [0, 0],
            "completeness": [0, 0],
        }

        def tokens(value: str) -> set[str]:
            return set(re.findall(r"\b[a-zA-Z]{4,}\b", value.lower()))

        def similar(left: str, right: str) -> float:
            a, b = tokens(left), tokens(right)
            if not a or not b:
                return 0.0
            return len(a & b) / len(a | b)

        for (payload,) in payload_rows:
            response = ArbitrationResponse.model_validate_json(payload)
            verdict_issues = response.verdict.issues
            for critique in response.critiques:
                dimension = critique.dimension.value
                for issue in critique.issues:
                    overrule_counts[dimension][1] += 1
                    retained = any(
                        critique.dimension in merged.dimensions
                        and (
                            similar(issue.problem, merged.problem) >= 0.30
                            or similar(issue.quote, merged.quote) >= 0.50
                        )
                        for merged in verdict_issues
                    )
                    if not retained:
                        overrule_counts[dimension][0] += 1

        overruling_rate = {
            dimension: round(overruled / assessed, 4) if assessed else 0.0
            for dimension, (overruled, assessed) in overrule_counts.items()
        }

        return Analytics(
            total_arbitrations=total,
            average_overall_score=round(avg_score, 2),
            average_confidence=round(avg_confidence, 4),
            clean_rate=round(clean / total, 4) if total else 0,
            review_rate=round(review / total, 4) if total else 0,
            reject_rate=round(reject / total, 4) if total else 0,
            critic_issue_counts={row[0]: row[1] for row in critic_rows},
            critic_average_scores={row[0]: round(row[2], 2) for row in critic_rows},
            severity_counts={row[0]: row[1] for row in severity_rows},
            issue_type_counts={row[0]: row[1] for row in issue_rows},
            agreement_rate=round(avg_agreement, 4),
            overruling_rate=overruling_rate,
        )

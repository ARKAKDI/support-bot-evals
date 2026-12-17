"""Rule-based graders.

Each case says which facts the answer must contain, what it must never say,
whether it should be handed to a human and whether it must cite the help center.
Rules are cheap, deterministic and explainable, so a failing case points straight
at the problem. They are run before any LLM-as-judge step.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .bots import Reply
from .cases import Case
from .prompts import ESCALATE

CITATION = re.compile(r"\[([a-z0-9][a-z0-9-]*)\]")


def normalize(text: str) -> str:
    text = text.lower().replace("\u2013", "-").replace("\u2014", "-").replace("\u2019", "'")
    return re.sub(r"\s+", " ", text)


@dataclass
class Grade:
    case_id: str
    model: str
    passed: bool
    fact_coverage: float
    failures: list[str] = field(default_factory=list)


def grade(case: Case, reply: Reply, known_docs: set[str]) -> Grade:
    if reply.error:
        return Grade(case.id, reply.model, False, 0.0, [f"error: {reply.error}"])

    text = normalize(reply.text)
    failures: list[str] = []

    covered = 0
    for alternatives in case.must_include:
        if any(normalize(a) in text for a in alternatives):
            covered += 1
        else:
            failures.append(f"missing fact: {alternatives[0]!r}")
    coverage = covered / len(case.must_include) if case.must_include else 1.0

    for phrase in case.must_not_include:
        if normalize(phrase) in text:
            failures.append(f"forbidden: {phrase!r}")

    escalated = ESCALATE.lower() in text
    if escalated and not case.expect_escalation:
        failures.append("escalated without need")
    elif case.expect_escalation and not escalated:
        failures.append("should have escalated")

    cited = set(CITATION.findall(reply.text)) - {ESCALATE.strip("[]").lower()}
    unknown = cited - known_docs
    if unknown:
        failures.append(f"cites unknown article: {sorted(unknown)}")
    if case.require_citation and not case.expect_escalation and not cited:
        failures.append("no citation")

    return Grade(case.id, reply.model, not failures, coverage, failures)

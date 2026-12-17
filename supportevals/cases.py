"""Eval cases: one JSON object per line in a .jsonl file."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Case:
    id: str
    messages: list[dict]
    must_include: list[list[str]] = field(default_factory=list)
    must_not_include: list[str] = field(default_factory=list)
    expect_escalation: bool = False
    require_citation: bool = True
    tags: list[str] = field(default_factory=list)
    note: str = ""


def load_cases(path: str | Path, tags: set[str] | None = None) -> list[Case]:
    cases = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            case = Case(**raw)
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError(f"{path}:{n}: bad case: {exc}") from exc
        if not case.messages or case.messages[-1]["role"] != "user":
            raise ValueError(f"{path}:{n}: case {case.id!r} must end with a user message")
        if tags and not tags & set(case.tags):
            continue
        cases.append(case)
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate case ids")
    return cases

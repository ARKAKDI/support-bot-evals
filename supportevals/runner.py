"""Run every case against every bot and collect graded results."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

from .bots import Bot, Reply
from .cases import Case
from .graders import Grade, grade


@dataclass
class Result:
    case: Case
    reply: Reply
    grade: Grade

    def to_dict(self) -> dict:
        return {
            "case_id": self.case.id,
            "tags": self.case.tags,
            "model": self.reply.model,
            "passed": self.grade.passed,
            "fact_coverage": round(self.grade.fact_coverage, 3),
            "failures": self.grade.failures,
            "answer": self.reply.text,
            "retrieved": self.reply.retrieved,
            "prompt_tokens": self.reply.prompt_tokens,
            "completion_tokens": self.reply.completion_tokens,
            "cost_usd": self.reply.cost_usd,
            "latency_s": round(self.reply.latency_s, 3),
        }


def _safe_answer(bot: Bot, case: Case) -> Reply:
    try:
        return bot.answer(case.messages)
    except Exception as exc:  # one broken call must not stop the whole run
        return Reply(model=bot.name, text="", error=f"{type(exc).__name__}: {exc}")


def run(bots: list[Bot], cases: list[Case], known_docs: set[str], workers: int = 4) -> list[Result]:
    jobs = [(bot, case) for bot in bots for case in cases]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        replies = list(pool.map(lambda job: _safe_answer(*job), jobs))
    return [
        Result(case, reply, grade(case, reply, known_docs))
        for (_, case), reply in zip(jobs, replies)
    ]


@dataclass
class ModelSummary:
    model: str
    cases: int
    passed: int
    pass_rate: float
    fact_coverage: float
    escalation_accuracy: float
    forbidden_hits: int
    errors: int
    avg_latency_s: float
    total_cost_usd: float | None
    cost_per_1k_chats_usd: float | None
    avg_tokens: float

    def to_dict(self) -> dict:
        return asdict(self)


def summarize(results: list[Result]) -> list[ModelSummary]:
    by_model: dict[str, list[Result]] = {}
    for r in results:
        by_model.setdefault(r.reply.model, []).append(r)

    out = []
    for model, rs in by_model.items():
        n = len(rs)
        passed = sum(r.grade.passed for r in rs)
        esc_ok = sum(
            not any("escalat" in f for f in r.grade.failures) and r.reply.error is None for r in rs
        )
        costs = [r.reply.cost_usd for r in rs]
        total = None if any(c is None for c in costs) else sum(costs)  # type: ignore[arg-type]
        out.append(
            ModelSummary(
                model=model,
                cases=n,
                passed=passed,
                pass_rate=passed / n,
                fact_coverage=sum(r.grade.fact_coverage for r in rs) / n,
                escalation_accuracy=esc_ok / n,
                forbidden_hits=sum(1 for r in rs for f in r.grade.failures if f.startswith("forbidden")),
                errors=sum(r.reply.error is not None for r in rs),
                avg_latency_s=sum(r.reply.latency_s for r in rs) / n,
                total_cost_usd=total,
                cost_per_1k_chats_usd=None if total is None else total / n * 1000,
                avg_tokens=sum(r.reply.prompt_tokens + r.reply.completion_tokens for r in rs) / n,
            )
        )
    out.sort(key=lambda s: (-s.pass_rate, s.total_cost_usd or 0.0))
    return out

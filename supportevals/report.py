"""Write results as Markdown (for humans / the GitHub job summary) and JSON (for diffs)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .runner import ModelSummary, Result


def _money(value: float | None) -> str:
    if value is None:
        return "n/a"
    if value == 0:
        return "$0"
    return f"${value:.4f}" if value < 1 else f"${value:.2f}"


def pick_best_value(summaries: list[ModelSummary], tolerance: float = 0.05) -> ModelSummary | None:
    """Cheapest model whose pass rate is within ``tolerance`` of the best one."""
    if not summaries:
        return None
    best = max(s.pass_rate for s in summaries)
    close = [s for s in summaries if s.pass_rate >= best - tolerance]
    return min(close, key=lambda s: (s.total_cost_usd if s.total_cost_usd is not None else float("inf"), -s.pass_rate))


def render_markdown(results: list[Result], summaries: list[ModelSummary], max_failures: int = 8) -> str:
    lines = ["# Support bot eval report", ""]
    n_cases = summaries[0].cases if summaries else 0
    lines += [f"{n_cases} cases x {len(summaries)} models.", ""]

    lines += [
        "| Model | Pass rate | Fact coverage | Escalation acc. | Forbidden | Errors | Avg latency | Cost / 1k chats |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        lines.append(
            f"| `{s.model}` | {s.pass_rate:.0%} ({s.passed}/{s.cases}) | {s.fact_coverage:.0%} | "
            f"{s.escalation_accuracy:.0%} | {s.forbidden_hits} | {s.errors} | {s.avg_latency_s:.2f}s | "
            f"{_money(s.cost_per_1k_chats_usd)} |"
        )

    choice = pick_best_value(summaries)
    if choice:
        lines += ["", f"**Best value:** `{choice.model}` (cheapest model within 5 points of the top pass rate)."]

    tags: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for r in results:
        for t in r.case.tags:
            tags[t][r.reply.model].append(r.grade.passed)
    models = [s.model for s in summaries]
    lines += ["", "## Pass rate by tag", "", "| Tag | " + " | ".join(f"`{m}`" for m in models) + " |"]
    lines.append("|---|" + "---:|" * len(models))
    for tag in sorted(tags):
        cells = []
        for m in models:
            vals = tags[tag].get(m, [])
            cells.append(f"{sum(vals)}/{len(vals)}" if vals else "-")
        lines.append(f"| {tag} | " + " | ".join(cells) + " |")

    lines += ["", "## Failures", ""]
    for m in models:
        failed = [r for r in results if r.reply.model == m and not r.grade.passed]
        lines.append(f"### `{m}`: {len(failed)} failed")
        for r in failed[:max_failures]:
            lines.append(f"- **{r.case.id}**: {'; '.join(r.grade.failures)}")
        if len(failed) > max_failures:
            lines.append(f"- ... and {len(failed) - max_failures} more (see results.jsonl)")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_reports(out_dir: str | Path, results: list[Result], summaries: list[ModelSummary]) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "results.jsonl").open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    (out / "summary.json").write_text(
        json.dumps([s.to_dict() for s in summaries], indent=2), encoding="utf-8"
    )
    report = out / "report.md"
    report.write_text(render_markdown(results, summaries), encoding="utf-8")
    return report

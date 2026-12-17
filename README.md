# support-bot-evals

Evals for a RAG customer-support bot. Each run answers a set of hard chats with
one or more models, grades every answer with simple rules and reports quality,
escalation behaviour and cost per model, so you can pick the cheapest model that
is still good enough and catch regressions before they reach customers.

The project ships with a synthetic help center for a made-up note-taking app,
**Quillnote** (8 articles in [`kb/`](kb)), and 24 hard chats
([`cases/hard_chats.jsonl`](cases/hard_chats.jsonl)): refund edge cases, a
customer quoting the wrong policy, a chargeback threat, a prompt injection, a
security report, a GDPR request, a multi-turn question, a vague "it doesn't
work" and a question in Russian.

No dependencies outside the Python standard library. `pytest` for tests.

## How it works

```
customer chat ──> BM25 retrieval over kb/*.md ──> prompt with excerpts ──> model (OpenRouter)
                                                                              │
report.md / summary.json / results.jsonl <── rule-based graders <── answer ───┘
```

For every case the graders check:

| Check | Fails when |
|---|---|
| `must_include` | a required fact is missing (each fact can list several acceptable wordings) |
| `must_not_include` | the answer makes a forbidden claim, e.g. "within 60 days" or "full refund" |
| `expect_escalation` | the bot should hand over to a human (`[ESCALATE]`) and does not, or does it without need |
| citations | no `[article-id]` citation, or a citation to an article that does not exist |

A case passes only if every check passes. Rules come first because they are free,
deterministic and point straight at the problem; an LLM judge for tone can sit on top.

Costs are the real per-call costs that OpenRouter returns (`usage.cost`), so the
report shows what 1,000 chats would cost with each model.

## Quick start

```bash
git clone https://github.com/ARKAKDI/support-bot-evals.git
cd support-bot-evals
python -m pip install -r requirements-dev.txt

make test       # unit tests
make offline    # full pipeline with the offline baselines, no API key needed

cp .env.example .env   # add OPENROUTER_API_KEY
make evals             # compare the models listed in models.txt
```

Or call the CLI directly:

```bash
python -m supportevals run \
  --models openai/gpt-4o-mini,google/gemini-2.5-flash \
  --tags billing,escalation \
  --min-pass-rate 0.8 \
  --out reports/latest
```

`--min-pass-rate` makes the command exit with code 1 when the first model (or
`--gate-model`) scores lower, which is what blocks a bad prompt change in CI.

## Example output

This report comes from the three offline baselines in
[`supportevals/bots.py`](supportevals/bots.py), so anyone can reproduce it
without an API key. They set the floor an LLM has to beat:

- `offline/no-retrieval` always sends the same polite canned reply;
- `offline/extractive` returns the help-center sentences closest to the question;
- `offline/extractive-guarded` adds the rules teams usually write first:
  escalation keywords, a retrieval-confidence threshold, an injection filter and
  a clarifying question for very short messages.

```
$ make offline   # latency column trimmed
24 cases x 3 models.

| Model                        | Pass rate    | Fact coverage | Escalation acc. | Forbidden | Errors | Cost / 1k chats |
|------------------------------|-------------:|--------------:|----------------:|----------:|-------:|----------------:|
| offline/extractive-guarded   | 83% (20/24)  |           85% |             96% |         0 |      0 |              $0 |
| offline/extractive           | 62% (15/24)  |           81% |             83% |         0 |      0 |              $0 |
| offline/no-retrieval         |  4% (1/24)   |           21% |             83% |         0 |      0 |              $0 |

Failures for offline/extractive-guarded:
- team-two-seats: missing fact: 'minimum of 3 seats'
- seat-reduction-refund: missing fact: 'prorated credit'; missing fact: 'next invoice'
- free-api-access: missing fact: 'Plus'
- russian-delete-account: missing fact: '30'; missing fact: 'Settings'; escalated without need; no citation
```

The remaining failures are exactly where keyword retrieval breaks down: a
follow-up question that depends on the previous turn, a question in another
language and an answer that has to combine two articles. Those are the cases an
LLM is for. The full report, with pass rate by tag, is in
[`reports/sample-offline/report.md`](reports/sample-offline/report.md).

For real models, add the `OPENROUTER_API_KEY` repository secret and run the
**LLM evals** workflow. It posts the same table, with real latency and cost, to
the GitHub job summary.

## CI

- [`ci.yml`](.github/workflows/ci.yml) runs the unit tests on Python 3.10 and 3.12
  and the offline evals on every push, gating on a 75% pass rate for the guarded
  baseline. Any change to the graders, retriever or cases shows up in the PR.
- [`llm-evals.yml`](.github/workflows/llm-evals.yml) runs every Monday (or on
  demand with your own model list), compares the models in `models.txt`, fails
  if the first model drops below the threshold and keeps the report for 90 days.

## Adding cases from real failed chats

The best eval set is the chats your bot already got wrong. Each line in a `.jsonl`
file is one case:

```json
{
  "id": "refund-monthly",
  "tags": ["billing"],
  "messages": [{"role": "user", "content": "I'm on the monthly plan. I want a refund for this month."}],
  "must_include": [["not refundable", "no refund"], ["cancel"]],
  "must_not_include": ["full refund", "refund has been issued"],
  "expect_escalation": false,
  "require_citation": true
}
```

A weekly routine that works well: take the chats where the customer rated the
bot badly or asked for a human, anonymise them, write the facts a good answer
must contain, add them here and rerun all models.

## Project layout

```
kb/                     synthetic help-center articles (one file = one citable article)
cases/hard_chats.jsonl  eval cases
supportevals/
  retrieval.py          BM25 retriever, no dependencies
  prompts.py            system prompt and context formatting
  providers.py          OpenRouter client with retries and Retry-After support
  bots.py               LLM bot + offline baselines
  graders.py            rule-based checks
  runner.py             parallel runs and per-model summary
  report.py             Markdown / JSON reports, "best value" pick
tests/                  pytest suite (19 tests)
```

## License

MIT

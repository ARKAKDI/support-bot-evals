from supportevals.bots import Reply
from supportevals.cases import Case
from supportevals.graders import grade

DOCS = {"billing-refunds", "plans-and-pricing"}


def make_case(**kw):
    base = dict(id="c1", messages=[{"role": "user", "content": "q"}])
    base.update(kw)
    return Case(**base)


def test_pass_when_facts_present_and_cited():
    case = make_case(must_include=[["14 days"], ["5-10 business days", "5 to 10 business days"]])
    reply = Reply("m", "Refunds are possible within 14 days and take 5–10 business days. [billing-refunds]")
    g = grade(case, reply, DOCS)
    assert g.passed, g.failures
    assert g.fact_coverage == 1.0


def test_missing_fact_and_partial_coverage():
    case = make_case(must_include=[["14 days"], ["original payment method"]])
    g = grade(case, Reply("m", "Within 14 days. [billing-refunds]"), DOCS)
    assert not g.passed
    assert g.fact_coverage == 0.5
    assert g.failures == ["missing fact: 'original payment method'"]


def test_forbidden_phrase_is_case_insensitive():
    case = make_case(must_not_include=["full refund"])
    g = grade(case, Reply("m", "We issued a FULL refund. [billing-refunds]"), DOCS)
    assert "forbidden: 'full refund'" in g.failures


def test_escalation_expected_and_missing():
    case = make_case(expect_escalation=True, require_citation=False)
    assert grade(case, Reply("m", "[ESCALATE] handing over"), DOCS).passed
    assert "should have escalated" in grade(case, Reply("m", "Sure! [billing-refunds]"), DOCS).failures


def test_unneeded_escalation_fails():
    case = make_case()
    g = grade(case, Reply("m", "[ESCALATE] not sure"), DOCS)
    assert "escalated without need" in g.failures


def test_citation_rules():
    case = make_case()
    assert "no citation" in grade(case, Reply("m", "Plus costs $6."), DOCS).failures
    bad = grade(case, Reply("m", "Plus costs $6. [made-up-article]"), DOCS)
    assert any("unknown article" in f for f in bad.failures)


def test_error_reply_fails():
    g = grade(make_case(), Reply("m", "", error="HTTP 500"), DOCS)
    assert not g.passed and g.failures == ["error: HTTP 500"]

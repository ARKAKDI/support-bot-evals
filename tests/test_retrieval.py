from supportevals.kb import split_article
from supportevals.retrieval import tokenize


def test_split_article_uses_headings():
    md = "# Title\nIntro line.\n\n## First\nOne.\n## Second\nTwo.\n"
    chunks = split_article("doc", md)
    assert [(c.heading, c.text) for c in chunks] == [("", "Intro line."), ("First", "One."), ("Second", "Two.")]
    assert all(c.title == "Title" and c.doc_id == "doc" for c in chunks)


def test_tokenize_drops_stopwords_and_case():
    assert tokenize("How do I Export my notes?") == ["export", "notes"]


def test_refund_question_hits_billing_article(retriever):
    hits = retriever.search("can I get a refund for my annual plan", k=3)
    assert hits[0].chunk.doc_id == "billing-refunds"


def test_rate_limit_question_hits_api_article(retriever):
    hits = retriever.search("getting 429 too many requests from the API")
    assert hits[0].chunk.doc_id == "api-limits"


def test_unrelated_question_has_low_score(retriever):
    hits = retriever.search("android home screen widget")
    assert not hits or hits[0].score < 4.0

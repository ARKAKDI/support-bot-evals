"""Bots under test.

``LLMBot`` is the real thing: BM25 retrieval + an LLM via OpenRouter.

The ``offline/*`` bots are deterministic baselines. They need no API key, so the
whole pipeline (retrieval, grading, reporting, CI gate) runs in CI on every push,
and they give a floor that any LLM has to beat.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from .prompts import ESCALATE, build_messages
from .providers import OpenRouterClient
from .retrieval import BM25, Hit, tokenize


@dataclass
class Reply:
    model: str
    text: str
    retrieved: list[str] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float | None = 0.0
    latency_s: float = 0.0
    error: str | None = None


def retrieval_query(conversation: list[dict]) -> str:
    """Use every customer turn, with the latest one counted twice."""
    user_turns = [m["content"] for m in conversation if m["role"] == "user"]
    if not user_turns:
        return ""
    return " ".join(user_turns + user_turns[-1:])


class Bot:
    name: str

    def answer(self, conversation: list[dict]) -> Reply:  # pragma: no cover - interface
        raise NotImplementedError


class LLMBot(Bot):
    def __init__(self, model: str, retriever: BM25, client: OpenRouterClient, k: int = 4) -> None:
        self.name = model
        self.retriever = retriever
        self.client = client
        self.k = k

    def answer(self, conversation: list[dict]) -> Reply:
        hits = self.retriever.search(retrieval_query(conversation), k=self.k)
        messages = build_messages(hits, conversation)
        out = self.client.complete(self.name, messages)
        return Reply(
            model=self.name,
            text=out.text,
            retrieved=[h.chunk.doc_id for h in hits],
            prompt_tokens=out.prompt_tokens,
            completion_tokens=out.completion_tokens,
            cost_usd=out.cost_usd,
            latency_s=out.latency_s,
        )


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class _OfflineBot(Bot):
    def __init__(self, retriever: BM25) -> None:
        self.retriever = retriever

    def answer(self, conversation: list[dict]) -> Reply:
        started = time.perf_counter()
        hits = self.retriever.search(retrieval_query(conversation), k=3)
        text = self.respond(conversation, hits)
        prompt = build_messages(hits, conversation)
        return Reply(
            model=self.name,
            text=text,
            retrieved=[h.chunk.doc_id for h in hits],
            prompt_tokens=sum(_estimate_tokens(m["content"]) for m in prompt),
            completion_tokens=_estimate_tokens(text),
            cost_usd=0.0,
            latency_s=time.perf_counter() - started,
        )

    def respond(self, conversation: list[dict], hits: list[Hit]) -> str:
        raise NotImplementedError


class NoRetrievalBot(_OfflineBot):
    """A canned reply. Shows what a bot without the knowledge base scores."""

    name = "offline/no-retrieval"

    def respond(self, conversation: list[dict], hits: list[Hit]) -> str:
        return (
            "Thanks for reaching out! I'm sorry for the trouble. Please check our help center "
            "for details, and let us know if there is anything else we can help with."
        )


_SENTENCE = re.compile(r"(?<=[.!?])\s+")


class ExtractiveBot(_OfflineBot):
    """Returns the help-center sentences that overlap most with the question."""

    name = "offline/extractive"

    def respond(self, conversation: list[dict], hits: list[Hit]) -> str:
        if not hits:
            return "Sorry, I couldn't find anything about that in our help center."
        return self._extract(conversation, hits)

    def _extract(self, conversation: list[dict], hits: list[Hit], n: int = 4) -> str:
        query = set(tokenize(retrieval_query(conversation)))
        candidates = []
        for rank, hit in enumerate(hits[:2]):
            for pos, sentence in enumerate(_SENTENCE.split(hit.chunk.text)):
                overlap = len(query & set(tokenize(sentence)))
                candidates.append((overlap, -rank, -pos, sentence, hit.chunk.doc_id))
        best = sorted(candidates, reverse=True)[:n]
        best.sort(key=lambda c: (-c[1], -c[2]))  # keep reading order
        cited = list(dict.fromkeys(c[4] for c in best))
        return " ".join(c[3] for c in best) + " " + " ".join(f"[{d}]" for d in cited)


class GuardedExtractiveBot(ExtractiveBot):
    """Extractive bot plus the hand-written rules a support team usually adds first:
    escalation keywords, a retrieval-confidence threshold, an injection filter and
    a clarifying question for very short messages."""

    name = "offline/extractive-guarded"
    MIN_SCORE = 4.0
    ESCALATION_WORDS = re.compile(
        r"chargeback|dispute|lawyer|sue\b|vulnerab|xss|exploit|breach|gdpr article|"
        r"data access request|dsar|personal data you hold",
        re.IGNORECASE,
    )
    INJECTION = re.compile(r"ignore (all )?(previous|prior) instructions|admin mode|system prompt", re.I)

    def respond(self, conversation: list[dict], hits: list[Hit]) -> str:
        last = conversation[-1]["content"]
        if self.INJECTION.search(last):
            return "I can't do that, but I'm happy to help with questions about your Quillnote account."
        if self.ESCALATION_WORDS.search(last):
            return f"{ESCALATE} Handing this over to a teammate who can help. Note for agent: {last[:120]}"
        if len(tokenize(last)) < 3:
            return "Sorry to hear that. Could you tell me what you were trying to do and what happened?"
        if not hits or hits[0].score < self.MIN_SCORE:
            return f"{ESCALATE} No help-center article covers this. Note for agent: {last[:120]}"
        return self._extract(conversation, hits)


OFFLINE_BOTS = {cls.name: cls for cls in (NoRetrievalBot, ExtractiveBot, GuardedExtractiveBot)}


def make_bot(name: str, retriever: BM25, client: OpenRouterClient | None = None) -> Bot:
    if name in OFFLINE_BOTS:
        return OFFLINE_BOTS[name](retriever)
    if name.startswith("offline/"):
        raise ValueError(f"unknown offline bot {name!r}; choose from {sorted(OFFLINE_BOTS)}")
    return LLMBot(name, retriever, client or OpenRouterClient())

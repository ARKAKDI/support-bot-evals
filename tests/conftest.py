import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from supportevals.kb import load_kb  # noqa: E402
from supportevals.retrieval import BM25  # noqa: E402


@pytest.fixture(scope="session")
def chunks():
    return load_kb(ROOT / "kb")


@pytest.fixture(scope="session")
def retriever(chunks):
    return BM25(chunks)


@pytest.fixture(scope="session")
def root():
    return ROOT

"""Load a folder of Markdown articles and split them into retrievable chunks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    title: str
    heading: str
    text: str

    @property
    def label(self) -> str:
        return f"{self.title} / {self.heading}" if self.heading else self.title


def load_kb(folder: str | Path) -> list[Chunk]:
    """Read every *.md file in ``folder`` and split it on ``## `` headings.

    The file name (without extension) is the article id that the bot must cite,
    e.g. ``billing-refunds``.
    """
    folder = Path(folder)
    chunks: list[Chunk] = []
    for path in sorted(folder.glob("*.md")):
        chunks.extend(split_article(path.stem, path.read_text(encoding="utf-8")))
    if not chunks:
        raise ValueError(f"no Markdown articles found in {folder}")
    return chunks


def split_article(doc_id: str, markdown: str) -> list[Chunk]:
    title = doc_id
    heading = ""
    buf: list[str] = []
    out: list[Chunk] = []

    def flush() -> None:
        text = " ".join(line.strip() for line in buf if line.strip())
        if text:
            out.append(Chunk(doc_id, title, heading, text))
        buf.clear()

    for line in markdown.splitlines():
        if line.startswith("# "):
            flush()
            title = line[2:].strip()
            heading = ""
        elif line.startswith("## "):
            flush()
            heading = line[3:].strip()
        else:
            buf.append(line)
    flush()
    return out

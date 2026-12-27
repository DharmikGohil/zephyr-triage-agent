"""Splits a reStructuredText page into passages: by heading first, then by size."""

import re
from dataclasses import dataclass

UNDERLINE = re.compile(r"^([#*=\-~^\"+])\1{2,}\s*$")
MARKUP = (
    (re.compile(r"^\.\. _.*$", re.M), ""),  # link targets
    (re.compile(r"^\s*:[\w-]+:.*$", re.M), ""),  # directive options
    (re.compile(r"^\s*\.\. (?:[\w-]+)::\s*", re.M), ""),  # directive names, keeping their text
    (re.compile(r":[\w:]+:`([^`<]+?)(?:\s*<[^>]*>)?`"), r"\1"),  # roles such as :ref:`text <x>`
    (re.compile(r"``([^`]+)``"), r"\1"),
)


@dataclass(frozen=True)
class Chunk:
    heading: str
    text: str


def split_page(title: str, text: str, max_words: int = 200, overlap: int = 40) -> list[Chunk]:
    if not 0 <= overlap < max_words:
        raise ValueError("overlap must be smaller than max_words")
    chunks: list[Chunk] = []
    for heading, body in _sections(title, text):
        words = _clean(body).split()
        step = max_words - overlap
        for start in range(0, max(1, len(words) - overlap), step):
            part = words[start : start + max_words]
            if part:
                chunks.append(Chunk(heading, " ".join(part)))
    return chunks


def _clean(text: str) -> str:
    for pattern, replacement in MARKUP:
        text = pattern.sub(replacement, text)
    return text


def _sections(title: str, text: str) -> list[tuple[str, str]]:
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = [(title, [])]
    skip = False
    for position, line in enumerate(lines):
        if skip:
            skip = False
            continue
        following = lines[position + 1] if position + 1 < len(lines) else ""
        is_heading = line.strip() and not line[0].isspace() and UNDERLINE.match(following)
        if is_heading and not UNDERLINE.match(line):
            sections.append((line.strip(), []))
            skip = True
        elif not UNDERLINE.match(line):
            sections[-1][1].append(line)
    return [(heading, "\n".join(body)) for heading, body in sections]

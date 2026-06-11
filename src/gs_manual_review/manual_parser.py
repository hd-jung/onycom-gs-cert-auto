from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader

from .types import ManualPage


PAGE_MARKER_RE = re.compile(r"(?im)^\s*(?:\[\[page\s*:\s*(\d+)\]\]|(?:page|p)\s*[:.\-]?\s*(\d+)\s*)$")


def parse_manual(path: Path) -> list[ManualPage]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _parse_pdf(path)
    if suffix in {".md", ".txt"}:
        return _parse_text(path)
    raise ValueError(f"Unsupported manual format: {path.suffix}")


def _parse_pdf(path: Path) -> list[ManualPage]:
    reader = PdfReader(str(path))
    return [
        ManualPage(page_number=index, text=(page.extract_text() or "").strip())
        for index, page in enumerate(reader.pages, start=1)
    ]


def _parse_text(path: Path) -> list[ManualPage]:
    content = path.read_text(encoding="utf-8")
    if "\f" in content:
        return [
            ManualPage(page_number=index, text=chunk.strip())
            for index, chunk in enumerate(content.split("\f"), start=1)
            if chunk.strip()
        ]

    matches = list(PAGE_MARKER_RE.finditer(content))
    if not matches:
        return [ManualPage(page_number=1, text=content.strip())]

    pages: list[ManualPage] = []
    for index, match in enumerate(matches):
        page_number = int(match.group(1) or match.group(2))
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        pages.append(ManualPage(page_number=page_number, text=content[start:end].strip()))
    return pages

from __future__ import annotations

import io
from dataclasses import dataclass

import pdfplumber


@dataclass
class ParsedPDF:
    pages_text: list[tuple[int, str]]
    pages_tables: list[tuple[int, list[list[list[str | None]]]]]


def parse_pdf(data: bytes) -> ParsedPDF:
    pages_text: list[tuple[int, str]] = []
    pages_tables: list[tuple[int, list[list[list[str | None]]]]] = []

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            pages_text.append((i, page.extract_text() or ""))
            try:
                tbls = page.extract_tables() or []
            except Exception:
                tbls = []
            pages_tables.append((i, tbls))

    return ParsedPDF(pages_text=pages_text, pages_tables=pages_tables)


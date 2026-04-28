from __future__ import annotations


def table_to_markdown(table: list[list[str | None]]) -> str:
    if not table:
        return ""
    rows = [[c if c is not None else "" for c in r] for r in table]
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]

    header = rows[0]
    sep = ["---"] * width
    body = rows[1:] if len(rows) > 1 else []

    def fmt(r: list[str]) -> str:
        return "| " + " | ".join((c or "").replace("\n", " ").strip() for c in r) + " |"

    return "\n".join([fmt(header), fmt(sep), *[fmt(r) for r in body]])


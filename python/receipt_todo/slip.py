"""Sections of tasks -> Markdown for the receipt engine."""

from __future__ import annotations

import datetime as dt

from receipt_todo.tasks import Section, parse_tasks

# Task text is safe as is: the engine reads directives (`!image(...)`, `!qr(...)`)
# only at the start of a line, and every task line starts with "- [ ] ". The only
# markup that applies inside item text is inline styling (`*`, `~~`, backticks),
# which never raises. Newlines cannot occur (tasks are single lines), so the only
# cleanup needed is collapsing whitespace.


def _clean(text: str) -> str:
    return " ".join(text.split())


def open_count(sections: list[Section]) -> int:
    return sum(1 for section in sections for task in section.tasks if not task.done)


def build_slip(sections: list[Section], *, include_done: bool = False, today: dt.date | None = None) -> str | None:
    """Return the slip Markdown, or None when there is nothing to print."""
    today = today or dt.date.today()
    blocks: list[str] = []
    for section in sections:
        tasks = [t for t in section.tasks if include_done or not t.done]
        if not tasks:
            continue
        lines = []
        name = _clean(section.name)
        if name:
            lines.append(f"## {name}")
            lines.append("")
        lines.extend(f"- [{'x' if t.done else ' '}] {_clean(t.text)}" for t in tasks)
        blocks.append("\n".join(lines))
    if not blocks:
        return None
    count = open_count(sections)
    footer = f"{count} open task{'s' if count != 1 else ''}"
    head = f"# TODO\n\n!text(font=sans,size=16,align=center): {today.strftime('%a %d %b %Y')}\n\n---"
    return "\n\n".join([head, *blocks, "---", f"!text(font=sans,size=16,align=center): {footer}"]) + "\n"


def slip_from_text(text: str, *, include_done: bool = False) -> str | None:
    """The slip for todo text, or None when there is nothing to print."""
    return build_slip(parse_tasks(text), include_done=include_done)

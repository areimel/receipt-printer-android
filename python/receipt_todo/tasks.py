"""Parse a Markdown/text file into sections of tasks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_TASK_RE = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(\S.*?)\s*$")


@dataclass
class Task:
    text: str
    done: bool = False


@dataclass
class Section:
    name: str = ""  # empty for tasks that come before any heading
    tasks: list[Task] = field(default_factory=list)


def parse_tasks(text: str) -> list[Section]:
    """Return the sections of ``text``, in file order.

    Headings (``#`` to ``######``) start a section. Task lines are
    ``- [ ] text`` or ``- [x] text`` (``*``/``+`` bullets and ``[X]`` also work,
    any indentation; nested tasks are flattened). Every other line is ignored.
    Sections without tasks are kept; the slip builder drops them.
    """
    sections: list[Section] = []
    current: Section | None = None
    for line in text.lstrip("﻿").splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            current = Section(name=heading.group(1))
            sections.append(current)
            continue
        task = _TASK_RE.match(line)
        if task:
            if current is None:
                current = Section()
                sections.append(current)
            current.tasks.append(Task(text=task.group(2), done=task.group(1) in "xX"))
    return sections

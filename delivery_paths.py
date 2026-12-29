"""Resolve only explicit, unambiguous POSIX paths in a task brief."""

import re
from pathlib import PurePosixPath


_START = r"(?:^|(?<=[.!?:]))[ \t]*(?:[-*][ \t]+)?"
_ROOT = re.compile(_START + r"you\s+are\s+working\s+in\b", re.I | re.M)
_OUTPUT = re.compile(_START + r"write\s+the\s+final\s+deliverable\s+to\b", re.I | re.M)
_VALUE = re.compile(r"\s+`([^`\r\n]+)`[ \t]*(?:\.(?=\s|$)|(?=\r?\n|$))")


def _one_path(brief, directive):
    paths = set()
    for match in directive.finditer(brief):
        value = _VALUE.match(brief, match.end())
        if not value:
            return ""
        paths.add(value[1])
    return paths.pop() if len(paths) == 1 else ""


def _absolute(path):
    # Check components before any normalization can mask a suspicious path.
    return path == "/" or (
        path.startswith("/") and
        all(part not in ("", ".", "..") and re.fullmatch(r"[\w. -]+", part)
            for part in path[1:].split("/"))
    )


def resolve_brief(brief: str, workdir: str) -> tuple[str, str]:
    """Return a working directory and ZIP path, or leave both overrides off.

    This is a lexical check on task-container paths, not a filesystem check.
    """
    root = _one_path(brief, _ROOT)
    target = _one_path(brief, _OUTPUT)
    if (all(map(_absolute, (workdir, root, target)))
            and PurePosixPath(root).is_relative_to(workdir)
            and PurePosixPath(root) in PurePosixPath(target).parents
            and PurePosixPath(target).suffix.lower() == ".zip"):
        return root, target
    return workdir, ""

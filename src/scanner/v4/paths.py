"""Gitignore-style path patterns, as CODEOWNERS uses them. Matching only.

`*` matches within one folder, `**` across folders, `?` one character. A pattern with a `/` in it
(other than at the end) is anchored to the repository root; one without matches at any depth. A
pattern ending in `/` matches everything inside that folder.
"""

import re
from functools import lru_cache


@lru_cache(maxsize=None)
def _translate(pattern: str) -> re.Pattern:
    anchored = pattern.startswith("/") or "/" in pattern.rstrip("/")
    directory_only = pattern.endswith("/")
    body = pattern.strip("/")
    out, i = [], 0
    while i < len(body):
        if body.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif body.startswith("**", i):
            out.append(".*")
            i += 2
        elif body[i] == "*":
            out.append("[^/]*")
            i += 1
        elif body[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(body[i]))
            i += 1
    prefix = "^" if anchored else "^(?:.*/)?"
    if directory_only:
        suffix = "/.*$"
    elif body.endswith("/*"):
        suffix = "$"  # `docs/*` covers files in docs/, not in its subfolders
    else:
        suffix = "(?:/.*)?$"
    return re.compile(prefix + "".join(out) + suffix)


def path_matches(pattern: str, path: str) -> bool:
    """Whether a repository path matches a gitignore-style pattern."""
    return _translate(pattern).match(path) is not None

"""Which area of code a path belongs to, for signal 8. Matching only: no counting or reporting.

An area is the CODEOWNERS path that owns a file. Where no rule names owners for it (or there's no
CODEOWNERS at all), the area is the file's top-level folder, and files at the root form one area.
"""

from scanner.v4.models import CodeownersRule

ROOT_AREA = "Files at the root"


def area_of(path: str, rule: CodeownersRule | None) -> str:
    """The area of a path, given the CODEOWNERS rule that matches it, if any."""
    if rule is not None and rule.owners:
        return rule.pattern
    folder, slash, _rest = path.partition("/")
    return f"{folder}/" if slash else ROOT_AREA

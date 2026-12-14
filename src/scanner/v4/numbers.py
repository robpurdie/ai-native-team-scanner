"""How the report writes a count: 1,000 and up with commas. Never for pull request numbers, which
are names, not quantities.
"""


def with_commas(number: int) -> str:
    return f"{number:,}"

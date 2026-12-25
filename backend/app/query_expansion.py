import re

TERM_PAIRS = {
    "user-level thread": "ULT",
    "kernel-level thread": "KLT",
    "process control block": "PCB",
}


def _compile_term_pattern(term: str) -> re.Pattern[str]:
    """Match a term on whole words, allowing spaces/hyphens and an optional plural s."""
    parts = [re.escape(part) for part in re.split(r"[\s-]+", term.strip())]
    joined = r"[\s-]+".join(parts)
    return re.compile(rf"\b{joined}s?\b", re.IGNORECASE)


_COMPILED_PAIRS = [
    (
        long_term,
        short_term,
        _compile_term_pattern(long_term),
        _compile_term_pattern(short_term),
    )
    for long_term, short_term in TERM_PAIRS.items()
]


def expand_query(question: str) -> str:
    """Append missing acronym/expanded forms in parentheses without removing words."""
    additions = []
    for long_term, short_term, long_pattern, short_pattern in _COMPILED_PAIRS:
        has_long = bool(long_pattern.search(question))
        has_short = bool(short_pattern.search(question))

        if has_long and not has_short:
            additions.append(short_term)
        elif has_short and not has_long:
            additions.append(long_term)

    if not additions:
        return question
    return f"{question} ({', '.join(additions)})"

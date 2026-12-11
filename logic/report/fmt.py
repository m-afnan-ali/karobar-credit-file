"""
Shared display helpers: Pakistani (lakh) digit grouping and month labels.

Owner: Teammate 4. Standard library only, no imports from other logic/ modules
(books/integrity.py and score/score.py import from here).
"""
from __future__ import annotations

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def lakh(n: float) -> str:
    """2514000 -> '25,14,000'; -37667 -> '-37,667'; 999 -> '999'."""
    neg = n < 0
    s = str(int(round(abs(n))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if neg and s != "0" else "") + s


def rs(n) -> str:
    """Amount with the Rs prefix in lakh format; '-' if it isn't a number."""
    try:
        return f"Rs {lakh(float(n))}"
    except (TypeError, ValueError):
        return "-"


def month_label(ym) -> str:
    """'2026-09' -> 'Sep 2026'. Anything that isn't YYYY-MM is returned unchanged."""
    s = str(ym) if ym is not None else ""
    if len(s) == 7 and s[4] == "-" and s[:4].isdigit() and s[5:].isdigit() and 1 <= int(s[5:]) <= 12:
        return f"{_MONTHS[int(s[5:]) - 1]} {s[:4]}"
    return s


def plural(n, word: str, plural_word: str | None = None) -> str:
    """plural(1, 'month') -> '1 month'; plural(6, 'month') -> '6 months'."""
    return f"{n} {word if n == 1 else (plural_word or word + 's')}"

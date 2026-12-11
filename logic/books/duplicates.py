"""
Same payment in two places: a WhatsApp order (or khata line) that was paid online also shows up
on the bank or wallet statement. Counting both doubles the income.

We never delete anything ourselves: two real sales can have the same amount. We only flag the
likely repeat (yellow line + a plain message) so the owner can remove it in the review screen.
"""
from __future__ import annotations

from datetime import date

BANK_SOURCES = ("bank", "wallet")
MAX_DAYS_APART = 2          # an online payment usually lands the same day or within a day or two
FLAG_CONFIDENCE = 0.5       # below the 0.7 the review screen highlights


def _day(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _amount(value):
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def flag_bank_duplicates(new_lines: list[dict], confirmed: list[dict]) -> list[dict]:
    """
    new_lines: lines just read from a WhatsApp chat or khata (not yet confirmed); changed in place.
    confirmed: lines the owner already confirmed (any source).
    Each confirmed bank/wallet line can explain at most one new line (closest date wins).
    Returns [{"line": new_line, "bank": bank_line}, ...] for the warnings.
    """
    bank = [t for t in confirmed
            if t.get("source") in BANK_SOURCES and t.get("status") == "confirmed"
            and _day(t.get("date")) and _amount(t.get("amount"))]
    used, matches = set(), []
    for line in new_lines:
        if line.get("source") in BANK_SOURCES:
            continue
        d, amt = _day(line.get("date")), _amount(line.get("amount"))
        if not d or not amt:
            continue
        best = None
        for i, b in enumerate(bank):
            if i in used or b.get("direction") != line.get("direction") or _amount(b.get("amount")) != amt:
                continue
            gap = abs((_day(b["date"]) - d).days)
            if gap <= MAX_DAYS_APART and (best is None or gap < best[0]):
                best = (gap, i)
        if best is not None:
            used.add(best[1])
            line["confidence"] = min(float(line.get("confidence") or 1), FLAG_CONFIDENCE)
            matches.append({"line": line, "bank": bank[best[1]]})
    return matches


def _short_date(value) -> str:
    d = _day(value)
    return f"{d.day} {d.strftime('%b')}" if d else str(value)


def duplicate_warnings(matches: list[dict], limit: int = 4) -> list[str]:
    """Plain messages for the review screen, one per match (first few), plus a count."""
    if not matches:
        return []
    out = [f"{len(matches)} line(s) may already be in your bank or wallet statement (same amount, within "
           f"{MAX_DAYS_APART} days). If it's the same payment, delete the line here so it isn't counted twice."]
    for m in matches[:limit]:
        line, b = m["line"], m["bank"]
        desc = (b.get("description") or "").strip()[:40]
        out.append(f"Rs {float(line['amount']):,.0f} on {_short_date(line.get('date'))} looks like the bank line "
                   f"Rs {float(b['amount']):,.0f} on {_short_date(b.get('date'))}" + (f" ({desc})." if desc else "."))
    if len(matches) > limit:
        out.append(f"...and {len(matches) - limit} more (highlighted).")
    return out


def bank_overlap_note(new_bank_lines: list[dict], confirmed: list[dict]) -> list[str]:
    """When the statement is uploaded AFTER the chat/khata: say how many confirmed lines it may repeat."""
    probe = [dict(t, source="whatsapp", status="draft") for t in confirmed
             if t.get("source") not in BANK_SOURCES and t.get("status") == "confirmed"]
    fake_bank = [dict(t, status="confirmed") for t in new_bank_lines]
    n = len(flag_bank_duplicates(probe, fake_bank))
    if not n:
        return []
    return [f"{n} line(s) on this statement have the same amount and date (within {MAX_DAYS_APART} days) as WhatsApp or "
            "khata lines you already confirmed. If they're the same payments, they will be counted twice: "
            "upload the bank statement first next time, or reset and upload again."]


# ------------------------------------------------------------------ same line already confirmed from a khata/WhatsApp file
REPEAT_SOURCES = ("khata", "whatsapp")   # bank/wallet lines keep content ids, so overlapping statements still merge


def file_label(key) -> str:
    """uploads/alnoor/70c621f8b7-khata.csv -> khata.csv"""
    base = str(key or "").rsplit("/", 1)[-1]
    head, _, rest = base.partition("-")
    return rest if rest and len(head) >= 8 else base


def mark_repeats(new_lines: list[dict], confirmed: list[dict], new_file: str) -> tuple[int, list[dict]]:
    """
    A new line whose id is already in the books:
      - from an earlier upload of the SAME file (same file name): keep the id, so confirming replaces it (no double),
        and count it so the owner is told;
      - from a DIFFERENT file (e.g. the khata photo vs the khata CSV): it may be the same entry or a separate sale with
        the same date and amount. Give it its own id (so a real second sale isn't swallowed), highlight it, and let the
        owner decide.
    Returns (lines from the same file, [{"line", "old"}] matches from other files). Changes new_lines in place.
    """
    import hashlib
    have = {t.get("id"): t for t in confirmed if t.get("status") == "confirmed" and t.get("id")}
    label = file_label(new_file)
    same, other = 0, []
    for line in new_lines:
        if line.get("source") not in REPEAT_SOURCES:
            continue
        old = have.get(line.get("id"))
        if not old:
            continue
        if file_label(old.get("source_file")) == label:
            same += 1
            continue
        salt = hashlib.sha1(label.encode()).hexdigest()[:6]
        line["id"] = f"{line['id']}-{salt}"           # stable if this second file is uploaded again
        line["confidence"] = min(float(line.get("confidence") or 1), FLAG_CONFIDENCE)
        other.append({"line": line, "old": old})
    return same, other


def repeat_warnings(same: int, other: list[dict], new_file: str, limit: int = 4) -> list[str]:
    out = []
    if same:
        out.append(f"{same} line(s) are already in your books from an earlier upload of {file_label(new_file)}. "
                   "Confirming them won't add them twice.")
    if other:
        files = sorted({file_label(m["old"].get("source_file")) or "another file" for m in other})
        out.append(f"{len(other)} line(s) match lines already in your books from {', '.join(files)} (same date, amount and "
                   "in/out). If it's the same entry, untick it. If it's a separate sale, keep it and it will be added.")
        for m in other[:limit]:
            ln, old = m["line"], m["old"]
            out.append(f"Rs {float(ln['amount']):,.0f} on {_short_date(ln.get('date'))} is already in "
                       f"{file_label(old.get('source_file')) or 'your books'}"
                       + (f" ({(old.get('description') or '').strip()[:40]})." if old.get("description") else "."))
        if len(other) > limit:
            out.append(f"...and {len(other) - limit} more (highlighted).")
    return out

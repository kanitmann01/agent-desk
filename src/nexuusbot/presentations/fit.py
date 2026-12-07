"""Keep slide text inside its box without going under 14 pt.

A content slide that does not fit is shortened once. The shortened text
goes back through the digit guard. What is still too tall becomes as
many continuation slides as it needs. Each bullet stays one bullet:
wrapping uses lines of the budget, it does not invent a new bullet per
line. The point size never changes.

The same holds for the list-of-lines roles the templates share
(`agenda`, `bullets`). A table over its cap moves its last rows to a
continuation slide with the same header. An exhibit over its cap drops
its last item. Every fit note names the slide and what moved.

A title is the one exception to "the point size never changes": it is
measured against its own box (`fit_title`) and shrinks or wraps before
it can reach the body, with a floor size and a hard line maximum.
"""

from __future__ import annotations

import re

from nexuusbot.presentations.pipeline import _cap_title, guard_numbers

# The caps fit holds the roles to. The spec gives each role its cap;
# the outline tool refuses over-cap bodies at its own seam.
ROLE_CAPS = {
    "table": 6,
    "agenda": 8,
    "bullets": 5,
    "metrics": 4,
    "bars": 8,
    "timeline": 6,
    "matrix": 6,
    "steps": 6,
    "pillars": 4,
}
EXHIBIT_NOUNS = {"metrics": "figures", "bars": "values",
                 "timeline": "milestones", "matrix": "items",
                 "steps": "steps", "pillars": "pillars"}
EXHIBIT_ROLES = ("metrics", "bars", "timeline", "matrix", "steps", "pillars")
TEXT_ROLES = ("content", "agenda", "bullets")
# The one-paragraph text roles: the sentence under a big number and the
# quote itself. Their box budget comes from the rule's `slots.body`; a
# continuation slide keeps the body's other fields (the figure and its
# label, the attribution) as the context, the way a table's header
# repeats on its continuation.
SINGLE_LINE_FITS = {"bignum": ("bignum", "sentence"), "quote": ("quote", "quote")}


# Title fitting. A title is measured against its box and shrinks or
# wraps before it can cross into the body. The floor is the same 14 pt
# the rest of the deck keeps, the line maximum is hard, and the two
# ratios are the ones slot_budget already assumes.
TITLE_MIN_PT = 14
TITLE_MAX_LINES = 2
TITLE_LINE_HEIGHT = 1.2  # line height in em
TITLE_GLYPH_EM = 0.5     # an average glyph is half an em


def fit_title(title: str, box_width: float, box_height: float,
              max_lines: int = TITLE_MAX_LINES, max_pt: int | None = None) -> tuple[int, tuple[str, ...]]:
    """The point size and the wrapped lines for a title inside its box.

    `box_width` and `box_height` are inches. The largest size from
    `max_pt` (default 44) down to `TITLE_MIN_PT` that fits the box in no
    more than `max_lines` lines wins. When none fits, the words are all
    kept: the title wraps into as many lines as the box has room for at
    the floor (never more than `max_lines`). Nothing is truncated.
    """
    words = str(title).split()
    if not words:
        return TITLE_MIN_PT, ()
    top = max(int(max_pt or 44), TITLE_MIN_PT)
    limit = max(int(max_lines), 1)
    width_pt = max(float(box_width), 0.0) * 72
    height_pt = max(float(box_height), 0.0) * 72
    for size in range(top, TITLE_MIN_PT - 1, -1):
        lines = _wrap_words(words, _chars_across(width_pt, size))
        room = int(height_pt / (size * TITLE_LINE_HEIGHT))
        if len(lines) <= limit and len(lines) <= room:
            return size, lines
    # The floor is the documented give-up: no size above it can hold a line
    # in this box, so the words are kept at 14 pt rather than made smaller.
    room = int(height_pt / (TITLE_MIN_PT * TITLE_LINE_HEIGHT))
    return TITLE_MIN_PT, _spread_words(words, min(limit, max(room, 1)))


def _chars_across(width_pt: float, size: int) -> int:
    """How many average glyphs of this size fit on one line."""
    return max(int(width_pt / (size * TITLE_GLYPH_EM)), 1)


def _wrap_words(words: list[str], width: int) -> tuple[str, ...]:
    """Greedy word wrap. A word longer than the line stays whole."""
    lines = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return tuple(lines)


def _spread_words(words: list[str], count: int) -> tuple[str, ...]:
    """At most `count` lines, every word kept, the lines as even as they go."""
    lines = []
    remaining = list(words)
    for index in range(count):
        left = count - index
        if left == 1:
            lines.append(" ".join(remaining))
            break
        total = sum(len(word) + 1 for word in remaining)
        target = max(1, (total + left - 1) // left)
        line = []
        length = 0
        while remaining:
            word = remaining[0]
            extra = len(word) + (1 if line else 0)
            if line and length + extra > target:
                break
            line.append(remaining.pop(0))
            length += extra
        lines.append(" ".join(line))
    return tuple(line for line in lines if line)


def slot_budget(region: list, min_pt: int = 14, slack: float = 0.10) -> dict:
    """Characters per line and line count for a region in inches.

    An average glyph is half an em. Slack adds about ten percent.
    """
    width_pt = float(region[2]) * 72
    height_pt = float(region[3]) * 72
    chars = int(width_pt / (min_pt * 0.5) * (1 + slack))
    lines = int(height_pt / (min_pt * 1.2) * (1 + slack))
    return {"charsPerLine": max(chars, 1), "lines": max(lines, 1), "minPt": min_pt}


def fit_outline(outline: dict, recipe: dict, shorten, timeout: float,
                sources: list | None = None, min_pt: int | None = None) -> tuple[dict, list[str]]:
    """Return the outline and the slides that were shortened or split.

    `shorten(text, limit, timeout)` is called at most once per text
    slide. Continuation slides repeat until every slide fits the line
    budget. `min_pt` is the size the writer will draw, so the budget
    matches the slide. Every title is clamped to the recipe's declared
    `slots.title.maxChars`, and a title that had to be cut is a fit note
    that names the slide.
    """
    notes = []
    slides = []
    for slide in outline.get("slides") or []:
        slide, clamped = _clamp_title(slide, recipe)
        if clamped:
            notes.append(clamped)
        role = slide.get("role")
        if role in TEXT_ROLES:
            if slide.get("title"):
                slide = {**slide, "title": _cap_title(slide["title"])}
            slides.extend(_fit_text(slide, recipe, shorten, timeout, sources, min_pt, notes))
        elif role in SINGLE_LINE_FITS:
            slides.extend(_fit_single(slide, recipe, shorten, timeout, sources, min_pt, notes))
        elif role == "table":
            slides.extend(_fit_table(slide, notes))
        elif role in EXHIBIT_ROLES:
            slides.append(_fit_exhibit(slide, notes))
        else:
            slides.append(slide)
    # A continuation's "(cont.)" can push a title back over the limit, so
    # the final titles are the ones held to the recipe.
    fitted = []
    for slide in slides:
        slide, clamped = _clamp_title(slide, recipe)
        if clamped:
            notes.append(clamped)
        fitted.append(slide)
    return {**outline, "slides": fitted}, notes


def _title_limit(recipe: dict, role) -> int | None:
    """The title length the recipe declares for this role, or None."""
    rule = next((row for row in recipe.get("slides") or []
                 if isinstance(row, dict) and row.get("role") == role), {})
    limit = ((rule.get("slots") or {}).get("title") or {}).get("maxChars")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        return None
    return limit


_PARTIAL_FIGURE = re.compile(r"[$€£]?\d[\d,.]*$")


def _clamp_title(slide: dict, recipe: dict) -> tuple[dict, str]:
    """Clamp one slide's title to the recipe's limit and return the fit note.

    The cut lands between words and never ends on half a figure: a number
    the limit runs through is dropped whole, so a clamped title cannot
    print a shorter amount that means something else.
    """
    title = str(slide.get("title") or "")
    limit = _title_limit(recipe, slide.get("role"))
    if limit is None or len(title) <= limit:
        return slide, ""
    following = title[limit:limit + 1]
    cut = title[:limit].rstrip()
    if following and not following.isspace() and " " in cut:
        # Mid-word: back off to the last whole word inside the limit.
        cut = cut.rsplit(None, 1)[0].rstrip()
    partial = _PARTIAL_FIGURE.search(cut)
    if partial and (following.isdigit() or following in ".,%"):
        cut = cut[:partial.start()].rstrip(" ,.;:-$€£")
    if not cut:
        cut = title[:limit].rstrip()
    note = (f"{cut} ({slide.get('role')}): the title was {len(title)} characters; "
            f"cut to this slide's {limit}-character limit.")
    return {**slide, "title": cut}, note




def _fit_text(slide: dict, recipe: dict, shorten, timeout: float,
              sources: list | None, min_pt: int | None, notes: list[str]) -> list[dict]:
    """One text slide, shortened once if it must be, then continued."""
    role = slide.get("role")
    rule = next((row for row in recipe.get("slides") or [] if row.get("role") == role), {})
    body = (rule.get("slots") or {}).get("body") or {}
    region = body.get("region") or [0.9, 1.7, 11.5, 4.6]
    if min_pt is None:
        min_pt = int(body.get("minPt") or (16 if role in ("agenda", "bullets") else 14))
    min_pt = max(14, int(min_pt))
    budget = slot_budget(region, min_pt)
    limit = budget["charsPerLine"] * budget["lines"]
    bullets = [str(item) for item in (slide.get("bullets") or []) if str(item).strip()]
    if not _fits(bullets, budget):
        shorter = shorten("\n".join(bullets), limit, timeout)
        shorter = guard_numbers(shorter or "", sources or [], slide.get("citations") or [])
        rewritten = [line.strip() for line in shorter.splitlines() if line.strip()]
        bullets = rewritten or bullets
        notes.append(f"{slide.get('title')} (shortened)")
    return _continuations(slide, bullets, budget, notes)


def _fit_single(slide: dict, recipe: dict, shorten, timeout: float,
                sources: list | None, min_pt: int | None, notes: list[str]) -> list[dict]:
    """One paragraph that does not fit: shortened once, then continued.

    The text (a big number's sentence, a quote) is shortened at most
    once; what the box still cannot hold moves to continuation slides
    that keep the body's other fields as the context. The fit notes name
    the slide for the shorten and for every continuation.
    """
    role = slide.get("role")
    body_key, field = SINGLE_LINE_FITS[role]
    rule = next((row for row in recipe.get("slides") or [] if row.get("role") == role), {})
    box = (rule.get("slots") or {}).get("body") or {}
    region = box.get("region") or ([2.15, 4.05, 9.0, 1.1] if role == "bignum"
                                   else [1.7, 2.0, 9.9, 2.9])
    min_pt = int(box.get("minPt") or min_pt or 18)
    min_pt = max(14, int(min_pt))
    budget = slot_budget(region, min_pt)
    body = dict(slide.get(body_key) or {})
    text = str(body.get(field) or "").strip()
    pieces = []
    if text:
        if not _fits([text], budget):
            shorter = shorten(text, budget["charsPerLine"] * budget["lines"], timeout)
            shorter = guard_numbers(shorter or "", sources or [], slide.get("citations") or [])
            text = shorter.strip() or text
            notes.append(f"{slide.get('title')} (shortened)")
        remaining = [text]
        guard = 0
        while remaining and guard < 40:
            guard += 1
            taken, remaining = _take(remaining, budget)
            if not taken:
                break
            pieces.append(" ".join(taken))
    title = str(slide.get("title") or "")
    rows = []
    for index, piece in enumerate(pieces or [""]):
        fitted = {**slide, body_key: {**body, field: piece}}
        if index:
            fitted["title"] = f"{title} (cont.)"
            notes.append(f"{title} (cont.)")
        rows.append(fitted)
    return rows


def _fit_table(slide: dict, notes: list[str]) -> list[dict]:
    """A table over its cap: the last rows move to a continuation slide."""
    body = slide.get("table") or {}
    rows = [row for row in body.get("rows") or [] if isinstance(row, list)]
    cap = ROLE_CAPS["table"]
    if len(rows) <= cap:
        return [slide]
    header = body.get("header") or []
    title = str(slide.get("title") or "")
    moved = len(rows) - cap
    notes.append(f"{title}: {len(rows)} rows is over the cap of {cap}; "
                 f"the last {moved} rows moved to a continuation slide.")
    fitted = [{**slide, "table": {**body, "rows": rows[:cap]}}]
    rest = rows[cap:]
    while rest:
        fitted.append({**slide, "title": f"{title} (cont.)",
                       "table": {**body, "header": header, "rows": rest[:cap]}})
        rest = rest[cap:]
    return fitted


def _fit_exhibit(slide: dict, notes: list[str]) -> dict:
    """An exhibit over its cap: the last item is dropped, and the note says so."""
    role = slide.get("role")
    cap = ROLE_CAPS[role]
    items = _exhibit_items(role, slide)
    if not isinstance(items, list) or len(items) <= cap:
        return slide
    kept = items[:cap]
    if role == "bars":
        fitted = {**slide, "bars": {**slide["bars"], "values": kept}}
    elif role == "matrix":
        fitted = {**slide, "matrix": {**slide["matrix"], "items": kept}}
    else:
        fitted = {**slide, role: kept}
    dropped = len(items) - cap
    notes.append(f"{slide.get('title')}: {len(items)} {EXHIBIT_NOUNS[role]} is over "
                 f"the cap of {cap}; the last {dropped} were dropped.")
    return fitted


def _exhibit_items(role: str, slide: dict) -> list | None:
    """An exhibit's item list, wherever the role's body keeps it."""
    body = slide.get(role)
    if role == "bars" and isinstance(body, dict):
        return body.get("values")
    if role == "matrix" and isinstance(body, dict):
        return body.get("items")
    return body if isinstance(body, list) else None


def _continuations(slide: dict, bullets: list[str], budget: dict, notes: list[str]) -> list[dict]:
    """As many slides as the bullets need, each one inside the line budget."""
    title = str(slide.get("title") or "")
    rows = []
    remaining = list(bullets)
    first = True
    guard = 0
    while remaining and guard < 20:
        guard += 1
        taken, remaining = _take(remaining, budget)
        if not taken:
            break
        row = {**slide, "bullets": taken}
        if not first:
            row["title"] = f"{title} (cont.)"
            notes.append(f"{title} (cont.)")
        rows.append(row)
        first = False
    return rows or [{**slide, "bullets": bullets}]


def _take(bullets: list[str], budget: dict) -> tuple[list[str], list[str]]:
    """The prefix of bullets that fits, and the rest.

    A single bullet taller than the box is split once, at a line boundary,
    so the next loop can take the remainder.
    """
    taken = []
    used = 0
    width = budget["charsPerLine"]
    room = budget["lines"]
    for index, bullet in enumerate(bullets):
        need = _bullet_lines(bullet, width)
        if taken and used + need > room:
            return taken, bullets[index:]
        if need > room:
            piece, rest = _split_bullet(bullet, budget, room - used)
            if not piece:
                return taken, bullets[index:]
            taken.append(piece)
            rest_bullets = ([rest] if rest else []) + bullets[index + 1:]
            return taken, rest_bullets
        taken.append(bullet)
        used += need
    return taken, []


def _fits(bullets: list[str], budget: dict) -> bool:
    """Whether these bullets use no more lines than the box has."""
    used = sum(_bullet_lines(bullet, budget["charsPerLine"]) for bullet in bullets)
    return used <= budget["lines"]


def _bullet_lines(bullet: str, width: int) -> int:
    """How many lines one bullet wraps to. The bullet stays one bullet."""
    words = str(bullet).split()
    if not words:
        return 1
    lines = 1
    current = 0
    for word in words:
        if current and current + 1 + len(word) <= width:
            current += 1 + len(word)
            continue
        if current:
            lines += 1
            current = 0
        current = min(len(word), width)
        if len(word) > width:
            lines += (len(word) - 1) // width
            current = len(word) % width or width
    return lines


def _split_bullet(bullet: str, budget: dict, room: int) -> tuple[str, str]:
    """The first `room` lines of a bullet, and the text that remains."""
    if room < 1:
        return "", bullet
    words = str(bullet).split()
    width = budget["charsPerLine"]
    kept = []
    current = ""
    lines = 1
    index = 0
    while index < len(words):
        word = words[index]
        piece = word if not current else current + " " + word
        if len(piece) <= width:
            current = piece
            index += 1
            continue
        if current:
            kept.append(current)
            current = ""
            lines += 1
            if lines > room:
                break
            continue
        kept.append(word[:width])
        words[index] = word[width:]
        current = ""
        lines += 1
        if lines > room:
            index += 1
            break
    if current and lines <= room:
        kept.append(current)
    rest = " ".join(words[index:]).strip()
    return " ".join(kept).strip(), rest

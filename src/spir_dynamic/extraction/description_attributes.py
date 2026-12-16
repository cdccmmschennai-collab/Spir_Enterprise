"""
Read SIZE, WEIGHT and TYPE out of a DESCRIPTION OF PARTS text.

Only values that are written in the description are returned; anything missing
or ambiguous is None. The description itself is never modified.

  SIZE    inches first (6", 6'', 6 INCH, NPS 6 -> 6IN), otherwise millimetres
  WEIGHT  real weights only (9KG). Pressure ratings (150LB, 150#, CLASS 150)
          are not weights, so pounds count only after a WEIGHT label
  TYPE    only the value of an explicit "TYPE:" label
"""
from __future__ import annotations

import re
from typing import Any, NamedTuple, Optional


class DescriptionAttributes(NamedTuple):
    size: Optional[str] = None
    weight: Optional[str] = None
    type: Optional[str] = None


_VULGAR = {"¼": "1/4", "½": "1/2", "¾": "3/4", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8"}

# 1 1/2, 1-1/2, 2.1/2 | 3/4 | 6, 1.5, 12,5
_FRACTION = r"\d{1,2}/(?:2|4|8|16|32|64)(?!\d)"
_NUM = rf"(?:\d{{1,2}}(?:[ ]?[-.][ ]?|[ ]){_FRACTION}|{_FRACTION}|\d+(?:[.,]\d+)?)"
# A number must not start inside another number, word or part code.
_START = r"(?<![A-Z0-9./,])"

# ── Inches ────────────────────────────────────────────────────────────────────
_INCH_MARK = r"(?:[\"”“″]{1,2}|['’′]{2})"
_INCH_UNIT = (
    rf"(?:[ ]?{_INCH_MARK}(?:[ ]?IN(?:CH(?:ES)?)?\b)?"
    r"|[ ]?-?[ ]?INCH(?:ES)?\b"
    r"|IN\b"
    # A spaced "6 IN" is inches only where the word "in" could not be meant.
    r"|[ ]IN(?=[ ]*(?:$|[\n;,.)(/]|[X×][ ]*\d|CLASS\b|CL\b|SCH\b|DIA\b|NPS\b|NB\b|\d+[ ]?(?:#|LBS?\b))))"
)
_INCH_NUM = rf"(?:(?=\d{{1,2}}(?!\d)){_NUM})"
_INCH_RE = re.compile(
    rf"{_START}{_INCH_NUM}(?:{_INCH_UNIT})?(?:[ ]?[X×][ ]?{_INCH_NUM}(?:{_INCH_UNIT})?)*"
)
_INCH_PART_RE = re.compile(rf"({_INCH_NUM})({_INCH_UNIT})?")
_NPS_RE = re.compile(
    rf"\bNPS[ ]?[:\-]?[ ]?({_INCH_NUM})(?![\d#])(?:{_INCH_UNIT})?"
    rf"(?:[ ]?[X×][ ]?({_INCH_NUM})(?![\d#])(?![ ]?MM\b))?"
)

# ── Millimetres ───────────────────────────────────────────────────────────────
_MM_UNIT = r"[ ]?\(?MM\b\)?"
_DIM_LETTERS = r"(?:[ ]?(?:W|H|D|L|B|DB)\b)?"
_MM_DIMS_RE = re.compile(
    rf"{_START}(\d+(?:[.,]\d+)?){_DIM_LETTERS}(?:{_MM_UNIT})?"
    rf"[ ]?[X×][ ]?(\d+(?:[.,]\d+)?){_DIM_LETTERS}(?:(?:{_MM_UNIT})?"
    rf"[ ]?[X×][ ]?(\d+(?:[.,]\d+)?){_DIM_LETTERS})?{_MM_UNIT}"
)
_MM_SINGLE_RE = re.compile(rf"{_START}(\d+(?:[.,]\d+)?){_MM_UNIT}")
_DIAMETER_RE = re.compile(r"[Øø⌀∅][ ]?\d|\bDIA(?:METER)?\b")
_SIZE_LABEL_RE = re.compile(r"\b(?:SIZE|DIMENSIONS?)[ ]*(?:\([^)\n]*\))?[ ]*[:=]")

# A length, thickness or stroke is a measurement, but not the size of the part.
_NOT_SIZE = (
    r"(?:LENGTH|LONG|LGH?|LG|L|STROKE|THK|THICK(?:NESS)?|PITCH|CENT(?:RE|ER)S?"
    r"|CLEARANCE|TRAVEL|DEPTH|WIRE|WALL)"
)
# "WITH 5" CONNECTION" sizes an accessory, not the part.
_NOT_SIZE_BEFORE_RE = re.compile(rf"\b(?:{_NOT_SIZE}|WITH)\b[ ]*[.:=\-]*[ ]*\(?$")
# In 5/8" L=100 the L belongs to the 100 that follows it, not to the 5/8".
_NOT_SIZE_AFTER_RE = re.compile(
    rf"^[ ]*\)?[ ]*(?:NOM(?:INAL)?\.?[ ]*)?{_NOT_SIZE}\b(?![ .:=\-]*\d)"
)

# ── Weight ────────────────────────────────────────────────────────────────────
_KG = r"KGS?\b(?![ ]*[/*·-]?[ ]*(?:CM|M|MM|H|HR|S|F)\d?\b)"
_WEIGHT_LABEL = r"\b(?:WEIGHT|WT)\b[^\w\n]*"
_APPROX = r"(?:(?:CA|APPROX(?:IMATELY)?|ABOUT)\b[^\w\n]*)?"
_WEIGHT_KG_RE = re.compile(
    rf"{_WEIGHT_LABEL}{_APPROX}(?:{_NUM}[ ]?LBS?\b[^\w\n]*)?({_NUM})[ ]?{_KG}"
)
_WEIGHT_UNIT_FIRST_RE = re.compile(
    rf"{_WEIGHT_LABEL}\b(KG|LB|G)S?\b[ ]*[)\].]*[ ]*[:=\-]?[ ]*({_NUM})(?![\d/])"
)
_WEIGHT_OTHER_RE = re.compile(
    rf"{_WEIGHT_LABEL}{_APPROX}({_NUM})[ ]?(LBS?|POUNDS?|GRAMS?|GMS?|G)\b"
)
_ANY_KG_RE = re.compile(rf"{_START}({_NUM})[ ]?{_KG}")
_LOAD_BEFORE_RE = re.compile(r"\b(?:CAPACITY|SWL|WLL|LOAD|FORCE|PRESSURE|RATED|RATING)\b[^\w\n]*$")

# ── Type ──────────────────────────────────────────────────────────────────────
_TYPE_RE = re.compile(r"(?<![\w\-])TYPE[ ]*[:=][ ]*([^\n;]+)")
# "CONNECTION TYPE: FLANGED" describes a feature, not the part's own type.
_OTHER_TYPE_RE = re.compile(
    r"\b(?:CONNECTION|END|FLANGE|FACING|MOUNTING|CERTIFICATE|PROTECTION|ENCLOSURE|SPIR|SPARE)[ ]*$"
)
_NEXT_LABEL_RE = re.compile(r"[ ,]+[A-Z][A-Z.]*[ ]?:(?:[ ]|$)")


def extract_description_attributes(description: Any) -> DescriptionAttributes:
    """Return the (size, weight, type) stated in one description."""
    if not isinstance(description, str) or not description.strip():
        return DescriptionAttributes()
    text = _normalise(description)
    return DescriptionAttributes(_size(text), _weight(text), _type(text))


def _normalise(text: str) -> str:
    """Uppercase and collapse spaces; line breaks stay, they end a label's value."""
    for char, plain in _VULGAR.items():
        text = re.sub(rf"(?<=\d){char}", f" {plain}", text).replace(char, plain)
    lines = re.split(r"[\r\n\v\f]+", text.upper())
    return "\n".join(re.sub(r"\s+", " ", line).strip() for line in lines)


def _number(raw: str) -> Optional[str]:
    """Canonical number: 1 1/2 -> 1-1/2, 4.50 -> 4.5, 1,000 -> 1000. Zero -> None."""
    raw = raw.strip()
    if "/" in raw:
        parts = re.findall(r"\d+", raw)
        if int(parts[-2]) == 0:
            return None
        fraction = f"{int(parts[-2])}/{int(parts[-1])}"
        whole = int(parts[0]) if len(parts) == 3 else 0
        return f"{whole}-{fraction}" if whole else fraction
    raw = re.sub(r",(?=\d{3}$)", "", raw).replace(",", ".")
    value = float(raw)
    return f"{value:.4f}".rstrip("0").rstrip(".") if value else None


def _is_measurement(text: str, start: int, end: int) -> bool:
    """True when the number is labelled as a length, thickness, stroke, etc."""
    return bool(
        _NOT_SIZE_BEFORE_RE.search(text[:start]) or _NOT_SIZE_AFTER_RE.match(text[end:])
    )


def _size(text: str) -> Optional[str]:
    return _nps_size(text) or _inch_size(text) or _mm_size(text)


def _nps_size(text: str) -> Optional[str]:
    match = _NPS_RE.search(text)
    if not match:
        return None
    numbers = [_number(g) for g in match.groups() if g]
    return " X ".join(f"{n}IN" for n in numbers) if all(numbers) else None


def _inch_size(text: str) -> Optional[str]:
    for match in _INCH_RE.finditer(text):
        parts = [
            (p.group(1), bool(p.group(2)), match.start() + p.start(), match.start() + p.end())
            for p in _INCH_PART_RE.finditer(match.group(0))
        ]
        # Trailing numbers without an inch unit belong to something else
        # (2" X 100 MM), as does a trailing length (5/8" X 4" LG).
        while parts and (not parts[-1][1] or _NOT_SIZE_AFTER_RE.match(text[parts[-1][3]:])):
            parts.pop()
        if not parts or _NOT_SIZE_BEFORE_RE.search(text[:parts[0][2]]):
            continue
        # "12" in quotes is a quoted code, not twelve inches.
        if text[:parts[0][2]].endswith(('"', "“", "”")) and not re.search(
            r"IN(?:CH(?:ES)?)?$", text[parts[0][2]:parts[0][3]]
        ):
            continue
        numbers = [_number(p[0]) for p in parts]
        if all(numbers):
            return " X ".join(f"{n}IN" for n in numbers)
    return None


def _mm_size(text: str) -> Optional[str]:
    label = _SIZE_LABEL_RE.search(text)
    dims = (_MM_DIMS_RE.search(text, label.end()) if label else None) or _MM_DIMS_RE.search(text)
    if dims and not _is_measurement(text, dims.start(), dims.end()):
        numbers = [_number(g) for g in dims.groups() if g]
        if all(numbers):
            return "X".join(numbers) + "MM"

    # A lone mm value is the size only when nothing else competes with it.
    singles = list(_MM_SINGLE_RE.finditer(text))
    if len(singles) != 1 or len(_DIAMETER_RE.findall(text)) > 1:
        return None
    match = singles[0]
    if _is_measurement(text, match.start(), match.end()):
        return None
    # M10 X 35MM, 3-4 MM: the number is the tail of a longer expression.
    if re.search(r"\d[ ]?[A-Z]?[ ]?[X×\-][ ]?$", text[:match.start()]):
        return None
    number = _number(match.group(1))
    return f"{number}MM" if number else None


def _weight(text: str) -> Optional[str]:
    match = _WEIGHT_KG_RE.search(text)
    if match:
        return _with_unit(match.group(1), "KG")
    match = _WEIGHT_UNIT_FIRST_RE.search(text)
    if match:
        return _with_unit(match.group(2), match.group(1))
    match = _WEIGHT_OTHER_RE.search(text)
    if match:
        return _with_unit(match.group(1), "G" if match.group(2).startswith("G") else "LB")

    found = {
        _with_unit(m.group(1), "KG")
        for m in _ANY_KG_RE.finditer(text)
        if not _LOAD_BEFORE_RE.search(text[:m.start()])
    }
    return found.pop() if len(found) == 1 else None


def _with_unit(raw: str, unit: str) -> Optional[str]:
    number = _number(raw)
    return f"{number}{unit}" if number else None


def _type(text: str) -> Optional[str]:
    for match in _TYPE_RE.finditer(text):
        if _OTHER_TYPE_RE.search(text[:match.start()]):
            continue
        value = match.group(1)
        following = _NEXT_LABEL_RE.search(value)
        if following:
            value = value[:following.start()]
        value = value.strip(" .,-")
        if value:
            return value
    return None

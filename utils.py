import re
from typing import Optional, List, Tuple


def split_rechtsgrundlagen_str(rechtsgrundlagen: Optional[str]) -> List[str]:
        """Split legal basis entities by splitting the source string on newlines and semicolons"""
        # TODO check case 102837984
        if not rechtsgrundlagen:
            return []

        # Split by newlines first, then by semicolons
        items = []
        lines = rechtsgrundlagen.split('\n')

        for line in lines:
            # Split each line by semicolon
            line_items = line.split(';')
            for item in line_items:
                # Clean up whitespace and filter out empty items
                cleaned_item = item.strip()
                if cleaned_item and not "gesetze-im-internet.de" in cleaned_item:
                    items.append(cleaned_item)

        return items


def build_law_choice(item: dict) -> str:
    """Build the string a law (entry of data/gii/main_files.json) is matched against."""
    doc_title = item["doc_title"]
    short_title = item["short_title"]
    internal_short_title = item["internal_short_title"]
    choice = f"{doc_title} ({short_title})" if short_title else doc_title
    if internal_short_title and internal_short_title != short_title:
        choice += f" ({internal_short_title})"
    return choice


_REFERENCE_TOKEN = (
    r"(?:§§?|Art\.|Artikel|Anlagen?|Anhang|Abschnitt|Teil|Kapitel|Gebührennummer|"
    r"Absätze|Absatz|Abs\.|Sätze|Satz|S\.|Nummern|Nummer|Nrn?\.|Buchstaben?|Buchst\.|lit\.|"
    r"Unterabsatz|UAbs\.|Halbsatz|Alt\.|Alternative|ff\b\.?|f\.|laufende|lfd\.|zu\b|"
    r"bis|und|sowie|oder|i\.\s?V\.\s?m\.|in Verbindung mit|"
    r"\d+(?:\s?[a-z]{1,2}\b)?\.?|\(\d+[a-z]?\)|[A-Z](?:\.\d+)+|[a-z]\)|[,\-–])"
)
_REFERENCE_PREFIX = re.compile(rf"^(?:{_REFERENCE_TOKEN}\s*)+")
_LEADING_ARTICLE = re.compile(r"^(?:des|der|dem|den|zum|zur|im|in)\s+")


def split_reference(rechtsgrundlage: str) -> Tuple[Optional[str], str]:
    """Split e.g. '§ 44 Absatz 1 Bundeshaushaltsordnung (BHO)' into ('§ 44 Absatz 1', 'Bundeshaushaltsordnung (BHO)').

    Returns (None, rechtsgrundlage) if the reference applies to the whole law.
    """
    text = rechtsgrundlage.strip()
    m = _REFERENCE_PREFIX.match(text)
    # Only treat it as a partial reference if it contains an actual reference word
    # (a bare number such as in '1. SprengV' is part of the law's name)
    if not m or not re.search(r"§|Art|Anlage|Anhang|Abschnitt|Teil|Kapitel|Gebühr|Nr|Nummer", m.group(0)):
        return None, text
    article = m.group(0).strip().rstrip(",.-– ").strip()
    rest = _LEADING_ARTICLE.sub("", text[m.end():].strip())
    return (article or None), rest


# --- Law aliases -----------------------------------------------------------------

_ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV"]
_SGB_ORDINALS = ["", "Erstes", "Zweites", "Drittes", "Viertes", "Fünftes", "Sechstes", "Siebtes", "Achtes",
                 "Neuntes", "Zehntes", "Elftes", "Zwölftes", "Dreizehntes", "Vierzehntes"]


def normalize_abbreviation(abbreviation: str) -> str:
    """Normalize a GII abbreviation: 'AFuG 1997' -> 'AFuG', 'SGB 4' -> 'SGB IV', 'SGB 9 2018' -> 'SGB IX'."""
    a = " ".join(abbreviation.split())
    a = re.sub(r"\s+(?:19|20)\d\d$", "", a)  # version year suffix
    m = re.fullmatch(r"SGB (\d{1,2})", a)
    if m and int(m.group(1)) < len(_ROMAN):
        a = f"SGB {_ROMAN[int(m.group(1))]}"
    return a


_ORDINAL_STEM = re.compile(r"(?:es|en|er|e)$")
_SGB_PATTERNS = [
    re.compile(r"\bSGB\)?\s*[-–]?\s*([IVX]+|\d{1,2})\b"),  # "SGB IV", "SGB 4", "(SGB) IX"
    re.compile(r"\b([A-ZÄÖÜ][a-zäöü]+)\s+Buch(?:es)?\s+(?:des\s+)?Sozialgesetzbuch"),  # "Elftes Buches Sozialgesetzbuch"
    re.compile(r"Sozialgesetzbuch\s*(?:\(SGB\))?\s*[-–]?\s*([A-ZÄÖÜ][a-zäöü]+)\s+Buch"),  # "Sozialgesetzbuch (SGB) - Viertes Buch"
]


def sgb_books(text: str) -> List[str]:
    """Books of the Sozialgesetzbuch a text names, as normalized abbreviations, e.g. ['SGB IV']."""
    stems = [_ORDINAL_STEM.sub("", o) for o in _SGB_ORDINALS]
    books = []
    for pattern in _SGB_PATTERNS:
        for m in pattern.finditer(text):
            value = m.group(1)
            if value.isdigit():
                number = int(value)
            elif re.fullmatch(r"[IVX]+", value):
                number = _ROMAN.index(value) if value in _ROMAN else 0
            else:
                stem = _ORDINAL_STEM.sub("", value)
                number = stems.index(stem) if stem in stems[1:] else 0
            if 0 < number < len(_ROMAN) and f"SGB {_ROMAN[number]}" not in books:
                books.append(f"SGB {_ROMAN[number]}")
    return books


def abbreviation_key(abbreviation: str) -> str:
    """Comparison key that ignores case, hyphens, dots and spaces: 'ErbSt-DV' and 'ErbStDV' agree."""
    return re.sub(r"[\s.\-–]", "", abbreviation).lower()


def law_version_year(item: dict) -> int:
    """Version year of a law from its abbreviation ('UmwStG 2006' -> 2006), 0 if there is none.
    GII keeps old versions (UmwStG 1995, AEG of 1951); the newest one is usually the one cited."""
    m = re.search(r"\s((?:19|20)\d\d)$", item["short_title"] or "")
    return int(m.group(1)) if m else 0


def _clean_title(title: str) -> str:
    """Drop the citation and subtitle parts of a long title:
    'Sozialgesetzbuch (SGB) Viertes Buch (IV) - Gemeinsame Vorschriften ... - (Artikel I des Gesetzes ...)'
    -> 'Sozialgesetzbuch (SGB) Viertes Buch (IV)'."""
    t = " ".join(title.split())
    t = re.sub(r"\s*\((?:Artikel|Art\.)[^)]*\)?\s*$", "", t)
    t = re.split(r"\s+[-–]\s+", t)[0]
    return t.strip()


def law_abbreviations(item: dict) -> List[str]:
    """All normalized abbreviations of a law (entry of data/gii/main_files.json)."""
    result = []
    for a in (item["short_title"], item["internal_short_title"]):
        if a and len(a.split()) <= 3:
            n = normalize_abbreviation(a)
            if n not in result:
                result.append(n)
    return result


def build_law_aliases(item: dict) -> List[str]:
    """All names a law is matched against: the canonical choice string, the short name, the cleaned long title
    and the normalized abbreviation, each also combined with the abbreviation in parentheses."""
    abbreviations = law_abbreviations(item)
    names = [item["doc_title"], _clean_title(item["doc_title"]), item.get("short_name")]
    m = re.fullmatch(r"SGB ([IVX]+)", abbreviations[0]) if abbreviations else None
    if m and m.group(1) in _ROMAN:
        ordinal = _SGB_ORDINALS[_ROMAN.index(m.group(1))]
        names += [f"Sozialgesetzbuch {ordinal} Buch", f"{ordinal} Buch Sozialgesetzbuch"]
    aliases = [build_law_choice(item)]
    for name in names:
        if not name:
            continue
        name = " ".join(name.split())
        aliases.append(name)
        aliases += [f"{name} ({a})" for a in abbreviations]
    aliases += abbreviations
    return list(dict.fromkeys(aliases))


# --- Provision structure -----------------------------------------------------------

_LEVELS = [
    ("paragraph", r"§§?"),
    ("artikel", r"Art\.|Artikel"),
    ("anlage", r"Anlagen?"),
    ("anhang", r"Anhang|Anhänge"),
    ("kapitel", r"Kapitel"),
    ("gebuehrennummer", r"Gebührennummer"),
    ("absatz", r"Absätze|Absatz|Abs\."),
    ("satz", r"Sätze|Satz|S\."),
    ("nummer", r"Nummern|Nummer|Nrn?\."),
    ("buchstabe", r"Buchstaben?|Buchst\.|lit\."),
]
_LEVEL_ORDER = {"paragraph": 0, "artikel": 0, "anlage": 0, "anhang": 0, "kapitel": 0, "gebuehrennummer": 0, "absatz": 1, "satz": 2, "nummer": 3, "buchstabe": 4}
_PROVISION_TOKEN = re.compile(
    "|".join(f"(?P<{name}>{pattern})" for name, pattern in _LEVELS)
    + r"|(?P<paren>\((?P<paren_value>\d+[a-z]?)\))"
    + r"|(?P<range>\bbis\b|[-–])"
    + r"|(?P<value>\d+(?:\s?[a-z](?![\w.]))?|\b[a-z]\)?(?![\w.]))"
    + r"|(?P<other>\S+?)(?=\s|$|§|\()"
)


def parse_provision(provision: Optional[str]) -> List[dict]:
    """Parse a provision such as '§ 3 Absatz 1, 3 und 5' into a list of fully qualified references:
    [{'paragraph': '3', 'absatz': '1'}, {'paragraph': '3', 'absatz': '3'}, {'paragraph': '3', 'absatz': '5'}].

    Values of a range are joined as '10-12'. '§3(2)' counts as Absatz 2. Words the parser does not know
    ('ff.', 'i.V.m.', 'Halbsatz', ...) are skipped. Heuristic: returns [] if nothing could be parsed.
    """
    if not provision:
        return []
    refs: List[dict] = []
    current: dict = {}
    level: Optional[str] = None
    pending_range = False

    def emit(new_level: str, value: str) -> None:
        nonlocal current
        if refs and refs[-1] is current and new_level not in current:
            current[new_level] = value  # first value of a deeper level qualifies the latest reference
            return
        # sibling: keep the levels above, replace this level, drop the deeper ones
        depth = _LEVEL_ORDER[new_level]
        current = {k: v for k, v in current.items() if _LEVEL_ORDER[k] < depth}
        current[new_level] = value
        refs.append(current)

    for m in _PROVISION_TOKEN.finditer(provision):
        kind = m.lastgroup if m.lastgroup != "paren_value" else "paren"
        if kind in _LEVEL_ORDER:
            if _LEVEL_ORDER[kind] == 0 and kind != level:
                current = {}  # a new top-level reference starts
            level = kind
            pending_range = False
        elif kind == "paren":
            emit("absatz", m.group("paren_value"))
            level = "absatz"
        elif kind == "range":
            pending_range = bool(refs and level)
        elif kind == "value" and level:
            value = m.group("value").replace(" ", "").rstrip(")")
            if level != "buchstabe" and not value[0].isdigit():
                continue
            if pending_range and level in current:
                current[level] = f"{current[level]}-{value}"
                pending_range = False
            else:
                emit(level, value)
    return [dict(r) for r in refs]

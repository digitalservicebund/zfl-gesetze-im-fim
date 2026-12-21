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


abbreviation_regex = r"\(([A-Z][a-z]*[A-Z]\w*)\)"


def check_abbreviation_match(candidate: str, target: str, verbose: bool = False) -> bool:
    """Reject a match if both strings carry abbreviations in parentheses and none of them agree."""
    abbreviations = re.findall(abbreviation_regex, candidate)
    if not abbreviations:
        return True
    abbreviations_target = re.findall(abbreviation_regex, target)
    if not abbreviations_target:
        return True
    intersection = {a.lower() for a in abbreviations_target}.intersection(a.lower() for a in abbreviations)
    if not intersection:
        if verbose:
            print(f"Discarding match based on abbreviations: {abbreviations}, {abbreviations_target}")
        return False
    return True


_REFERENCE_TOKEN = (
    r"(?:§§?|Art\.|Artikel|Anlagen?|Anhang|Abschnitt|Teil|Kapitel|Gebührennummer|"
    r"Absatz|Abs\.|Sätze|Satz|S\.|Nummern|Nummer|Nrn?\.|Buchstabe|Buchst\.|lit\.|"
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

import html
import json
import os
import sys
from typing import Optional
import re

from rapidfuzz import fuzz, process, utils

# Add the current directory to Python path to import from step_1_scraper.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils import (
    split_rechtsgrundlagen_str, build_law_choice, build_law_aliases, law_abbreviations,
    normalize_abbreviation, split_reference, parse_provision, sgb_books, abbreviation_key, law_version_year,
)

SCORE_THRESHOLD = 80

# --- Laws: canonical choice string (the join key), fuzzy aliases and an abbreviation index ---
laws = []
alias_choices = []  # fuzzy pool (abbreviations excluded: "SGB V" vs "SGB IV" would score 91)
alias_to_law = []
abbreviation_to_laws = {}
with open("data/gii/main_files.json", "r", encoding='utf-8') as f:
    for item in json.load(f)["items"]:
        index = len(laws)
        abbreviations = law_abbreviations(item)
        laws.append({
            "choice": build_law_choice(item),
            "eli": item["work_eli"],
            "abbreviations": abbreviations,
            # what a Rechtsgrundlage may give in parentheses for this law
            "keys": {abbreviation_key(a) for a in [*abbreviations, item["short_name"]] if a},
            "year": law_version_year(item),
            "base_abbreviation": normalize_abbreviation(item["short_title"] or ""),
        })
        for alias in build_law_aliases(item):
            if alias not in abbreviations:
                alias_choices.append(alias)
                alias_to_law.append(index)
        for a in abbreviations:
            abbreviation_to_laws.setdefault(a, set()).add(index)


def _pick_newest(abbreviation: str, indexes: set) -> Optional[int]:
    """The law an abbreviation names: the only one, or, if all are versions of it ('UmwStG 1995',
    'UmwStG 2006'), the newest. Otherwise (KraftfAusbV 2001 is also 'BKV') it is ambiguous."""
    if len(indexes) == 1:
        return next(iter(indexes))
    if any(laws[i]["base_abbreviation"] != abbreviation for i in indexes):
        return None
    ranked = sorted(indexes, key=lambda i: laws[i]["year"], reverse=True)
    return ranked[0] if laws[ranked[0]]["year"] > laws[ranked[1]]["year"] else None




def sort_tokens(text: str) -> str:
    """token_sort_ratio(a, b) == ratio(sort_tokens(a), sort_tokens(b)); sorting the aliases once is much faster."""
    return " ".join(sorted(utils.default_process(text).split()))


processed_aliases = [sort_tokens(a) for a in alias_choices]
unique_abbreviations = {a: i for a, ix in abbreviation_to_laws.items() if (i := _pick_newest(a, ix)) is not None}

_PAREN = re.compile(r"\(([^()]{2,80})(?:\)|$)")
_BARE_ABBREVIATION = re.compile(r"[A-ZÄÖÜ][\wÄÖÜäöüß./-]*(?: [\dIVX]+)?")
_LAW_ABBREVIATION = re.compile(r"[A-ZÄÖÜ][a-zäöü]*[A-ZÄÖÜ][\w-]*")


def abbreviations_in(text: str) -> list:
    """Normalized abbreviations named in a Rechtsgrundlage: books of the SGB, abbreviations in parentheses
    (also 'Batterierecht-Durchführungsgesetz - BattDG'), or the whole name if it is one."""
    found = []
    for m in _PAREN.finditer(text):
        found += [part.strip() for part in re.split(r"\s+[-–]\s+", m.group(1)) if part.strip()]
    if _BARE_ABBREVIATION.fullmatch(text) and len(text) <= 30:
        found.append(text)
    # explicit abbreviations first: in "§ 152 SGB IX Schwerbehindertenausweisverordnung (SchwbAwV)" the law is SchwbAwV
    return list(dict.fromkeys([*(normalize_abbreviation(a) for a in found), *sgb_books(text)]))


def strip_parentheses(text: str) -> str:
    """The title without its abbreviations: when titles agree this closely, differing abbreviations are variants
    ('Einführungsgesetz zum Bürgerlichen Gesetzbuche (EGBGB)' is 'BGBEG' in GII)."""
    return re.sub(r"\([^()]*(?:\)|$)", " ", text)


def abbreviations_agree(text_abbreviations: list, law: dict) -> bool:
    """Reject a match if the Rechtsgrundlage names abbreviations that look like law abbreviations
    (e.g. 'StromStV') and none of them is an abbreviation or the short name of the law."""
    candidates = [a for a in text_abbreviations if _LAW_ABBREVIATION.fullmatch(a) or a.startswith("SGB ")]
    if not candidates or not law["abbreviations"]:
        return True
    return any(abbreviation_key(a) in law["keys"] for a in candidates)


def match(rechtsgrundlage: str) -> dict:
    provision, name = split_reference(rechtsgrundlage)
    text_abbreviations = abbreviations_in(name)
    result = {
        "rechtsgrundlage": rechtsgrundlage,
        "law_name": name,
        "provision": provision,
        "provision_parts": parse_provision(provision),
    }

    # Fuzzy match of the law name against all aliases; keep the best one whose abbreviations agree
    candidates = process.extract(sort_tokens(name), processed_aliases, scorer=fuzz.ratio, limit=10)
    # on equal scores prefer the newest version of a law (UmwStG 2006 over UmwStG 1995)
    candidates.sort(key=lambda c: (c[1], laws[alias_to_law[c[2]]]["year"]), reverse=True)
    best = fuzzy = None
    for alias, score, i in candidates:
        law = laws[alias_to_law[i]]
        entry = {**result, "match": law["choice"], "matched_alias": alias_choices[i], "method": "fuzzy",
                 "score": score, "eli": law["eli"], "_law": law}
        best = best or entry
        if score <= SCORE_THRESHOLD:
            break
        if score >= 95 or abbreviations_agree(text_abbreviations, law) or \
                fuzz.ratio(sort_tokens(strip_parentheses(name)), sort_tokens(strip_parentheses(alias_choices[i]))) >= 92:
            fuzzy = entry
            break
        if best is entry:
            print(f"Discarding match based on abbreviations: {rechtsgrundlage!r} -> {alias!r}")

    # A unique abbreviation, e.g. "(KrWG)", "SGB IV", "(AFuG)" for "AFuG 1997", wins unless a strong fuzzy match
    # also carries one of the abbreviations
    for a in text_abbreviations:
        if a in unique_abbreviations:
            law = laws[unique_abbreviations[a]]
            if fuzzy and fuzzy["_law"] is not law and fuzzy["score"] >= 90 and \
                    any(abbreviation_key(t) in fuzzy["_law"]["keys"] for t in text_abbreviations):
                break
            fuzzy = {**result, "match": law["choice"], "matched_alias": a, "method": "abbreviation",
                     "score": 100.0, "eli": law["eli"], "_law": law}
            break

    if fuzzy:
        fuzzy.pop("_law")
        return {**fuzzy, "accepted": True}
    if best:
        best.pop("_law")
        return {**best, "accepted": False}
    return {**result, "match": None, "matched_alias": None, "method": None, "score": None, "eli": None,
            "accepted": False}


matching_results = []  # accepted matches
rejected_results = []  # above the threshold, but the abbreviations disagree (e.g. StromStV -> EnergieStV)
check_results = []  # below the threshold
memo = set()
counter = 0
max_iterations = 0

with open("data/leistung-steckbriefe.json", "r", encoding='utf-8') as f:
    for item in json.load(f)["items"]:
        for rechtsgrundlage in split_rechtsgrundlagen_str(item["rechtsgrundlagen"]):
            if rechtsgrundlage in memo:
                continue
            memo.add(rechtsgrundlage)
            counter += 1
            if max_iterations and counter >= max_iterations:
                break
            result = match(rechtsgrundlage)
            if result["accepted"]:
                matching_results.append(result)
            elif result["score"] is not None and result["score"] > SCORE_THRESHOLD:
                rejected_results.append(result)
            else:
                check_results.append(result)

print(f"{len(matching_results)} matched, {len(rejected_results)} rejected by abbreviation, "
      f"{len(check_results)} below threshold (of {counter})")

with open("data/rechtsgrundlage_to_eli_matching.json", "w", encoding='utf-8') as f:
    data = {
        "$about": "Results of matching the Rechtsgrundlagen of the services against the GII laws. "
                  "matching_results holds the accepted matches; 'match' is the law's build_law_choice() string, "
                  "'provision' the cited part (e.g. '§ 44 Absatz 1', null for the whole law) and 'provision_parts' "
                  "its parsed structure. rejected_results holds matches above the threshold whose abbreviations "
                  "disagree; check_results those below the threshold.",
        "metadata": {
            "max_iterations": max_iterations,
            "counter": counter,
            "score_threshold": SCORE_THRESHOLD,
        },
        "matching_results": matching_results,
        "rejected_results": rejected_results,
        "check_results": check_results,
    }
    json.dump(data, f, ensure_ascii=False, indent=4)


# save as HTML table
def table_row(result: dict) -> str:
    cells = [result["rechtsgrundlage"], result["provision"] or "", result["match"], result["matched_alias"],
             result["method"], result["score"]]
    return "<tr>" + "".join(f"<td>{html.escape(str(c)) if c is not None else ''}</td>" for c in cells) + "</tr>\n"


with open("reports/matching_results.html", "w", encoding='utf-8') as f:
    f.write("<!DOCTYPE html>\n")
    f.write("<html lang=\"en\">\n")
    f.write("<head>\n")
    f.write("<meta charset=\"UTF-8\">\n")
    f.write("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n")
    f.write("<title>Matching Results</title>\n")
    f.write("<style>\n")
    f.write("body { font-family: Arial, sans-serif; margin: 20px; }\n")
    f.write("table { border-collapse: collapse; width: 100%; margin-top: 20px; }\n")
    f.write("th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }\n")
    f.write("th { background-color: #f2f2f2; font-weight: bold; }\n")
    f.write("tr:nth-child(even) { background-color: #f9f9f9; }\n")
    f.write("</style>\n")
    f.write("</head>\n")
    f.write("<body>\n")
    f.write("<h1>Matching Results</h1>\n")
    f.write("<table>\n")
    f.write("<tr><th>Rechtsgrundlage</th><th>Provision</th><th>Match</th><th>Matched alias</th><th>Method</th><th>Score</th></tr>\n")
    for result in matching_results:
        f.write(table_row(result))
    f.write("</table>\n")
    f.write("<h1>Rejected by abbreviation</h1>\n")
    f.write("<table>\n")
    f.write("<tr><th>Rechtsgrundlage</th><th>Provision</th><th>Match</th><th>Matched alias</th><th>Method</th><th>Score</th></tr>\n")
    for result in rejected_results:
        f.write(table_row(result))
    f.write("</table>\n")
    f.write("<h1>Check Results</h1>\n")
    f.write("<table>\n")
    f.write("<tr><th>Rechtsgrundlage</th><th>Provision</th><th>Match</th><th>Matched alias</th><th>Method</th><th>Score</th></tr>\n")
    for result in check_results:
        f.write(table_row(result))
    f.write("</table>\n")
    f.write("</body>\n")
    f.write("</html>\n")

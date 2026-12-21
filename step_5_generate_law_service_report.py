#!/usr/bin/env python3
"""
Generate an HTML report listing all laws (from gesetze-im-internet) together with
the FIM services that name them as Rechtsgrundlage, and those services' processes.

Inputs:
    data/gii/main_files.json                    laws
    data/rechtsgrundlage_to_eli_matching.json   Rechtsgrundlage -> law matching (step 3)
    data/leistung-steckbriefe.json              services
    data/processes.json                         processes (process id == leistungsschluessel)

Output:
    reports/law_service_report.html                 laws with their services and processes
    reports/unmatched_rechtsgrundlagen_report.html  services with Rechtsgrundlagen that matched no law
    reports/assets/                                 shared CSS/JS, KERN UX CSS and fonts (copied from templates/)
"""

import json
import os
import re
import shutil
import sys
from datetime import datetime
from typing import Dict, List, Optional

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from jinja2 import Environment, FileSystemLoader, select_autoescape

from utils import (
    build_law_choice,
    split_reference,
    split_rechtsgrundlagen_str,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
KERN_DIR = os.path.join(TEMPLATE_DIR, "vendor", "kern")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
LAWS_PAGE = "law_service_report.html"
UNMATCHED_PAGE = "unmatched_rechtsgrundlagen_report.html"
NAV = [
    {"href": LAWS_PAGE, "label": "Gesetze"},
    {"href": UNMATCHED_PAGE, "label": "Nicht zugeordnete Rechtsgrundlagen"},
]


def load_json(path: str) -> dict:
    with open(os.path.join(BASE_DIR, path), "r", encoding="utf-8") as f:
        return json.load(f)


def format_date(timestamp: Optional[str]) -> str:
    if not timestamp:
        return "unbekannt"
    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).strftime("%d.%m.%Y, %H:%M Uhr")
    except ValueError:
        return timestamp


def article_key(article: str) -> tuple:
    """Sort references by their numbers, ignoring '§' vs '§§' etc."""
    numbers = [int(n) for n in re.findall(r"\d+", article)]
    return (numbers or [sys.maxsize], article.lower())


MIN_PREFIX_WORDS = 2
MIN_PREFIX_CHARS = 15
# Function words a shared prefix should not end on ("Eichung für" -> "Eichung")
_TRAILING_STOPWORDS = {
    "ab", "als", "am", "an", "auf", "aus", "bei", "bis", "das", "dem", "den", "der", "des", "die",
    "durch", "ein", "eine", "einem", "einen", "einer", "eines", "für", "gegen", "im", "in", "mit",
    "nach", "ohne", "oder", "sowie", "über", "um", "und", "unter", "vom", "von", "wegen", "zu", "zum", "zur",
}
_SEPARATORS = ",;:-–(/ "


def _common_word_prefix(a: str, b: str) -> str:
    """Longest common prefix of a and b that ends at a word boundary, without trailing separators."""
    words = []
    for wa, wb in zip(a.split(), b.split()):
        if wa != wb:
            break
        words.append(wa)
    while words and (words[-1].lower() in _TRAILING_STOPWORDS or not words[-1].strip(_SEPARATORS)):
        words.pop()
    return " ".join(words).rstrip(_SEPARATORS)


def _is_usable_prefix(prefix: str) -> bool:
    return len(prefix.split()) >= MIN_PREFIX_WORDS and len(prefix) >= MIN_PREFIX_CHARS


def group_by_prefix(services: List[dict]) -> List[dict]:
    """Group services whose names share a common word prefix.

    Returns tree nodes: {"service": s} for a single service, or
    {"label": prefix, "service": s or None, "children": [{"service": s, "suffix": "..."}]}
    where "service" is set if one of the services is named exactly like the prefix.
    """
    ordered = sorted(services, key=lambda s: s["name"].lower())
    clusters: List[List[dict]] = []
    prefix = ""
    for service in ordered:
        if clusters:
            candidate = _common_word_prefix(prefix, service["name"])
            if _is_usable_prefix(candidate):
                clusters[-1].append(service)
                prefix = candidate
                continue
        clusters.append([service])
        prefix = service["name"]

    nodes = []
    for cluster in clusters:
        if len(cluster) == 1:
            nodes.append({"service": cluster[0]})
            continue
        label = cluster[0]["name"]
        for s in cluster[1:]:
            label = _common_word_prefix(label, s["name"])
        head = next((s for s in cluster if s["name"].rstrip(_SEPARATORS) == label), None)
        children = [
            {"service": s, "suffix": s["name"][len(label):].lstrip(_SEPARATORS)}
            for s in cluster if s is not head
        ]
        nodes.append({"label": label, "service": head, "children": children})
    return nodes


def process_suffix(service_name: str, process_name: str) -> Optional[str]:
    """Rest of the process name if it shares a usable word prefix with its service's name.

    E.g. service "Anlagen zur Feuerbestattung - Anzeige der Inbetriebnahme Entgegennahme" and
    process "Anlagen zur Feuerbestattung - Anzeige der Inbetriebnahme bearbeiten" -> "bearbeiten".
    """
    prefix = _common_word_prefix(service_name, process_name)
    if not _is_usable_prefix(prefix):
        return None
    return process_name[len(prefix):].lstrip(_SEPARATORS) or None


def copy_assets() -> None:
    """Copy shared CSS/JS and the vendored KERN UX files next to the reports."""
    assets_dir = os.path.join(REPORTS_DIR, "assets")
    shutil.copytree(os.path.join(TEMPLATE_DIR, "assets"), assets_dir, dirs_exist_ok=True)
    shutil.copytree(KERN_DIR, os.path.join(assets_dir, "kern"), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("README.md"))


def format_number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


SERVICE_URL = "https://fimportal.de/leistung-steckbriefe/{id}"
PROCESS_URL = "https://fimportal.de/processes/{id}/{version}/{detaillierungsstufe}/{verwaltungspolitische_kodierung}"


def load_processes() -> Dict[str, List[dict]]:
    """Processes by leistungsschluessel (process id == leistungsschluessel).

    The export repeats a process once per verwaltungspolitische_kodierung; these are kept as
    variants of one process, each with its own FIM portal link. Only the latest versions are used.
    """
    data = load_json("data/processes.json")
    rows_by_id: Dict[str, List[dict]] = {}
    for item in data["items"]:
        rows_by_id.setdefault(item["id"], []).append(item)
    result: Dict[str, List[dict]] = {}
    for pid, rows in rows_by_id.items():
        latest = [r for r in rows if r.get("is_latest")] or rows
        variants = sorted(
            ({"code": r["verwaltungspolitische_kodierung"], "url": PROCESS_URL.format(**r)} for r in latest),
            key=lambda v: v["code"] or "",
        )
        result[pid] = [{
            "id": pid,
            "name": latest[0]["name"],
            "version": latest[0]["version"],
            "url": variants[0]["url"],
            "variants": variants,
        }]
    return result


def main() -> None:
    laws_data = load_json("data/gii/main_files.json")
    matching_data = load_json("data/rechtsgrundlage_to_eli_matching.json")
    services_data = load_json("data/leistung-steckbriefe.json")
    processes_data_meta = load_json("data/processes.json")["metadata"]
    processes_by_key = load_processes()

    # law choice string -> law index
    laws = []
    choice_to_law: Dict[str, int] = {}
    for item in laws_data["items"]:
        choice_to_law[build_law_choice(item)] = len(laws)
        abbreviations = [a for a in (item["short_title"], item["internal_short_title"]) if a]
        laws.append({
            "title": " ".join(item["doc_title"].split()),
            "short_title": item["short_title"],
            "internal_short_title": item["internal_short_title"]
            if item["internal_short_title"] != item["short_title"] else None,
            "url": item["url"],
            "search": " ".join([item["doc_title"], *abbreviations]).lower(),
            "services": {},  # leistungsschluessel -> {service, articles, whole}
        })

    # rechtsgrundlage -> law index (matching_results holds only the matches step 3 accepted)
    rg_to_law: Dict[str, int] = {
        result["rechtsgrundlage"]: choice_to_law[result["match"]]
        for result in matching_data["matching_results"]
        if result["match"] in choice_to_law
    }
    rejected = len(matching_data.get("rejected_results", []))

    unmatched_services = []
    matched_refs = unmatched_refs = 0
    for service in services_data["items"]:
        key = service["leistungsschluessel"]
        name = service["title"] or service["leistungsbezeichnung"] or key
        service_view = {
            "name": name,
            "key": key,
            "url": SERVICE_URL.format(id=key),
            "processes": sorted(
                ({**p, "suffix": process_suffix(name, p["name"])} for p in processes_by_key.get(key, [])),
                key=lambda p: p["name"].lower(),
            ),
        }
        unmatched = []
        for rg in split_rechtsgrundlagen_str(service["rechtsgrundlagen"]):
            law_index = rg_to_law.get(rg)
            if law_index is None:
                unmatched.append(rg)
                unmatched_refs += 1
                continue
            matched_refs += 1
            article, _ = split_reference(rg)
            entry = laws[law_index]["services"].setdefault(
                key, {"service": service_view, "articles": [], "whole": False}
            )
            if article is None:
                entry["whole"] = True
            elif article not in entry["articles"]:
                entry["articles"].append(article)
        if unmatched:
            unmatched_services.append({**service_view, "unmatched": unmatched})

    # Finalise laws: split into whole-law and partial references
    for law in laws:
        entries = law.pop("services").values()
        law["whole"] = sorted(
            (e["service"] for e in entries if e["whole"]), key=lambda s: s["name"].lower()
        )
        law["partial"] = [e["service"] for e in entries if not e["whole"]]
        by_article: Dict[str, List[dict]] = {}
        for e in entries:
            if not e["whole"]:
                for article in e["articles"]:
                    by_article.setdefault(article, []).append(e["service"])
        law["articles"] = [
            {"article": article, "nodes": group_by_prefix(by_article[article])}
            for article in sorted(by_article, key=article_key)
        ]
        law["service_count"] = len(law["whole"]) + len(law["partial"])
        law["process_count"] = sum(len(s["processes"]) for s in law["whole"] + law["partial"])

    laws_without_services = sum(1 for l in laws if not l["service_count"])
    # Only laws with at least one matched service are included in the report
    laws = [l for l in laws if l["service_count"]]
    laws.sort(key=lambda l: l["title"].lower())
    unmatched_services.sort(key=lambda s: s["name"].lower())

    stats = {
        "laws_total": len(laws) + laws_without_services,
        "laws_with_services": len(laws),
        "services": len(services_data["items"]),
        "services_with_law": len({
            s["key"] for l in laws for s in l["whole"] + l["partial"]
        }),
        "matched_refs": matched_refs,
        "unmatched_refs": unmatched_refs,
        "unmatched_services": len(unmatched_services),
        "rejected_matches": rejected,
    }
    stats["laws_without_services"] = laws_without_services
    stats["services_without_law"] = stats["services"] - stats["services_with_law"]

    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html"]))
    env.filters["num"] = format_number
    context = {
        "nav": NAV,
        "laws_href": LAWS_PAGE,
        "unmatched_href": UNMATCHED_PAGE,
        "stats": stats,
        "dates": {
            "services": format_date(services_data["metadata"].get("export_timestamp")),
            "processes": format_date(processes_data_meta.get("export_timestamp")),
            "laws": format_date(laws_data.get("export_timestamp")),
            "generated": datetime.now().strftime("%d.%m.%Y, %H:%M Uhr"),
        },
    }
    pages = [
        (LAWS_PAGE, {"page_title": "Gesetze", "laws": laws}),
        (UNMATCHED_PAGE, {"page_title": "Nicht zugeordnete Rechtsgrundlagen",
                          "unmatched_services": unmatched_services}),
    ]

    os.makedirs(REPORTS_DIR, exist_ok=True)
    copy_assets()
    for filename, page_context in pages:
        html = env.get_template(filename).render(current_page=filename, **context, **page_context)
        # Drop indentation and blank lines (the files are large; the templates have no <pre> blocks)
        html = re.sub(r"\n\s+", "\n", html)
        with open(os.path.join(REPORTS_DIR, filename), "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Report written to reports/{filename} ({len(html) / 1e6:.1f} MB)")

    for name, value in stats.items():
        print(f"  {name}: {value}")


if __name__ == "__main__":
    main()

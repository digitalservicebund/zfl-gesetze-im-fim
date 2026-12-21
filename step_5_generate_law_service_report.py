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
    check_abbreviation_match,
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

    # rechtsgrundlage -> law index (re-apply abbreviation check, which step 3 records but does not enforce)
    rg_to_law: Dict[str, int] = {}
    rejected = 0
    for result in matching_data["matching_results"]:
        if result["match"] not in choice_to_law:
            continue
        if not check_abbreviation_match(result["rechtsgrundlage"], result["match"]):
            rejected += 1
            continue
        rg_to_law[result["rechtsgrundlage"]] = choice_to_law[result["match"]]

    unmatched_services = []
    matched_refs = unmatched_refs = 0
    for service in services_data["items"]:
        key = service["leistungsschluessel"]
        service_view = {
            "name": service["title"] or service["leistungsbezeichnung"] or key,
            "key": key,
            "url": SERVICE_URL.format(id=key),
            "processes": sorted(processes_by_key.get(key, []), key=lambda p: p["name"].lower()),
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
        partial = [
            {**e["service"], "articles": sorted(e["articles"], key=article_key)}
            for e in entries if not e["whole"]
        ]
        law["partial"] = sorted(partial, key=lambda s: (article_key(s["articles"][0]), s["name"].lower()))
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

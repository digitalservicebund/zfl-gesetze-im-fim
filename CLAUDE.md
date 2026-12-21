# CLAUDE.md

An exploration spike linking FIM services (Leistungen) and processes to German federal law. Code quality is prototype level: there are no tests and no package structure, and the scripts sit at the repository root.

## Setup and running

- Use the venv: `source venv/bin/activate` (dependencies are in `requirements.txt`: rapidfuzz, Jinja2, pandas, requests).
- Run every script **from the repository root**. Paths such as `data/...` are relative to the current directory.
- `data/` is gitignored. It holds large generated JSON files (`leistung-steckbriefe.json` is about 26 MB), so inspect it with `python3 -c` or `jq` instead of reading it whole.

## Pipeline (run in order)

| Step | Script | Reads | Writes |
|---|---|---|---|
| 1 | `step_1_scraper.py` | FIM API | `data/leistung-steckbriefe.json`, `data/processes.json` |
| 2 | `step_2_gii_download.py` | gesetze-im-internet TOC | `data/gii/archives`, `data/gii/extracted` |
| 2 | `step_2_gii_parser.py` | `data/gii/extracted` | `data/gii/main_files.json` (about 6,160 laws) |
| 3 | `step_3_match_rechtsgrundlagen.py` | services + laws | `data/rechtsgrundlage_to_eli_matching.json`, `reports/matching_results.html` (takes about 70 s) |
| 5 | `step_5_generate_law_service_report.py` | all of the above | `reports/law_service_report.html`, `reports/unmatched_rechtsgrundlagen_report.html`, `reports/assets/` |

- `step_1a_visualize_data.py` writes `verify_parsing_real_data.html`, a check of the Rechtsgrundlagen parsing.
- **Stale scripts:** `step_2_ldml_parser.py` reads a hard-coded local NeuRIS folder. `step_4_generate_fna_tree.py` reads files that no longer exist (`raw_services_list.json`, `ldml_files_output.json`). Neither is part of the current pipeline.
- **Archive:** `archive/` holds old experiments (SQLite, Kuzu). Ignore it unless asked.

## Data model and gotchas

- **Rechtsgrundlagen** is a free-text field on each service. Split it with `utils.split_rechtsgrundlagen_str` (it splits on newlines and `;`).
- **Matching** (step 3) is a RapidFuzz `token_sort_ratio` comparison of each Rechtsgrundlage against a "choice" string per law.
  - Build that string with `utils.build_law_choice`, which gives `"{doc_title} ({short_title}) ({internal_short_title})"`.
  - The `match` field in the matching file is that string, and it is the join key back to the law.
  - **`eli`/`work_eli` are null everywhere**, so ELIs cannot be used to link.
- **Abbreviation check:** step 3 stores matches that failed `utils.check_abbreviation_match` (e.g. StromStV → EnergieStV). Consumers must apply the check again, as step 5 does.
- **Provisions:** `utils.split_reference` splits "§ 44 Absatz 1 BHO" into the provision and the law name. It returns `None` for the provision when the reference covers the whole law. It is a heuristic regex, so check changes against all matched Rechtsgrundlagen.
- **Process ID:** a process's `id` equals the service's `leistungsschluessel`. `processes.json` repeats each process once per `verwaltungspolitische_kodierung`.
- **FIM portal URLs:**
  - Service: `https://fimportal.de/leistung-steckbriefe/{leistungsschluessel}`. The URL takes the Leistungsschlüssel; `leistung_id` returns a 404.
  - Process: `https://fimportal.de/processes/{id}/{version}/{detaillierungsstufe}/{verwaltungspolitische_kodierung}`.

## Reports

- **Templates:** Jinja2 templates live in `templates/`.
- **Language:** user-facing report text is German.
- **Step 5 reports:** two pages, `law_service_report.html` (Venn overview plus the law list) and `unmatched_rechtsgrundlagen_report.html`. Both extend `templates/report_base.html`, which holds the nav bar, the prototype disclaimer, the data retrieval dates and the footer. Add a new page to `NAV` in step 5.
  - They use the KERN UX design system. KERN 2.10.1 CSS and a subset of Fira Sans are vendored in `templates/vendor/kern/`. Do not link to the CDN.
  - Shared CSS and JS (`report.css`, `filter.js`, a generic list search driven by `data-filter-*` attributes) live in `templates/assets/`. Step 5 copies them and the KERN files to `reports/assets/`, and the pages link to them, so the reports need that folder next to them. Edit the files in `templates/`, not the copies.
- **Testing:** nothing automated exists. To verify a report, regenerate it and check it in a browser. Headless Chrome needs to run outside the sandbox.

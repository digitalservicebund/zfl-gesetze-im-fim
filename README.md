# FIM and NeuRIS data exporation spike

This repository contains code that aims to combine data on services from FIM with German and EU law, with the aim to show e.g.:

- how many and what services are based on a certain law?
- what are the most interconnected laws?

Please note that big chunks of this analysis were vibe-coded and not properly tested. The data integration is also not 100% complete.

## Interesting parts

- `step_1_scaper.py`: Does scraping of the FIM API, writes results to data/raw_services_list.json
- `step_2_ldml_parser.py`: Scans a folder of NeuRIS LegalDocML.de files to build data/ldml_files_output.json with base facts of German legislation
- `step_3_match_rechtsgrundlagen.py`: Performs fuzzy matching to assign FIM *rechtsgrundlagen* to NeuRIS legislation, writes data/rechtsgrundlage_to_eli_matching.json
- `step_4_generate_fna_tree.py`: Compiles the generated data into an interactive HTML tree
- `step_5_generate_law_service_report.py`: Writes two linked reports in KERN UX style: `reports/law_service_report.html` (overview diagram, laws with their matched services and processes) and `reports/unmatched_rechtsgrundlagen_report.html` (services with unmatched Rechtsgrundlagen). Shared CSS, JS and fonts are copied to `reports/assets/`

## Missing implementation

- Extraction of the services' `rechtsgrundlagen` field is not 100% complete
- The FNA structure (`fna_mapping.json`) has been extracted from a PDF and might contain some errors

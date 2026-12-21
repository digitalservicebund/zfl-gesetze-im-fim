import json
import os
import sys
from typing import Optional
import re

from rapidfuzz import fuzz, process, utils

# Add the current directory to Python path to import from step_1_scraper.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils import split_rechtsgrundlagen_str

choices = []
choice_to_eli_mapping = {}
with open("data/gii/main_files.json", "r", encoding='utf-8') as f:
    data = json.load(f)
    for item in data["items"]:
        doc_title = item["doc_title"]
        short_title = item["short_title"]
        internal_short_title = item["internal_short_title"]
        choice = f"{doc_title} ({short_title})" if short_title else doc_title
        if internal_short_title and internal_short_title != short_title:
            choice += f" ({internal_short_title})"
        choices.append(choice)
        choice_to_eli_mapping[choice] = item["work_eli"]

matching_results = []
check_results = []
counter = 0
max_iterations = 0

memo = {}

abbreviation_regex = r"\(([A-Z][a-z]*[A-Z]\w*)\)"

def check_abbreviation_match(candidate: str, target: str) -> bool:
    abbreviations = re.findall(abbreviation_regex, candidate)
    if not abbreviations:
        return True
    abbreviations_target = re.findall(abbreviation_regex, target)
    if not abbreviations_target:
        return True
    intersection = {a.lower() for a in abbreviations_target}.intersection(a.lower() for a in abbreviations)
    if not intersection:
        print(f"Discarding match based on abbreviations: {abbreviations}, {abbreviations_target}")
        return False
    return True

with open("data/leistung-steckbriefe.json", "r", encoding='utf-8') as f:
    data = json.load(f)
    for item in data["items"]:
        
        rechtsgrundlagen = item["rechtsgrundlagen"]
        rechtsgrundlagen = split_rechtsgrundlagen_str(rechtsgrundlagen)
        for rechtsgrundlage in rechtsgrundlagen:
            if rechtsgrundlage in memo:
                continue
            else:
                result = process.extractOne(rechtsgrundlage, choices, scorer=fuzz.token_sort_ratio)
                memo[rechtsgrundlage] = result
            counter += 1
            if max_iterations and counter >= max_iterations:
                break

            if result and result[1] > 80:
                match, score, index = result
                if match in choice_to_eli_mapping and check_abbreviation_match(rechtsgrundlage, match):
                    eli = choice_to_eli_mapping[match]
                else:
                    eli = None
                matching_results.append({
                    "rechtsgrundlage": rechtsgrundlage,
                    "match": match,
                    "score": score,
                    "eli": eli
                })
            else:
                check_results.append({
                    "rechtsgrundlage": rechtsgrundlage,
                    "match": result[0] if result else None,
                    "score": result[1] if result else None,
                    "eli": choice_to_eli_mapping[result[0]] if result[0] in choice_to_eli_mapping else None
                })

with open("data/rechtsgrundlage_to_eli_matching.json", "w", encoding='utf-8') as f:
    data = {
        "$about": "This file contains the results of the matching process. The matching process is done by comparing the rechtsgrundlagen with the titles of the laws in the LDML files.",
        "metadata": {
            "max_iterations": max_iterations,
            "counter": counter
        },
        "matching_results": matching_results
    }
    json.dump(data, f, ensure_ascii=False, indent=4)


# save as HTML table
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
    f.write("<tr><th>Rechtsgrundlagen</th><th>Match</th><th>Score</th><th>ELI</th></tr>\n")
    for result in matching_results:
        f.write(f"<tr><td>{result['rechtsgrundlage']}</td><td>{result['match']}</td><td>{result['score']}</td><td>{result['eli']}</td></tr>\n")
    f.write("</table>\n")
    f.write("<h1>Check Results</h1>\n")
    f.write("<table>\n")
    f.write("<tr><th>Rechtsgrundlagen</th><th>Match</th><th>Score</th><th>ELI</th></tr>\n")
    for result in check_results:
        f.write(f"<tr><td>{result['rechtsgrundlage']}</td><td>{result['match']}</td><td>{result['score']}</td><td>{result['eli']}</td></tr>\n")
    f.write("</table>\n")
    f.write("</body>\n")
    f.write("</html>\n")

#!/usr/bin/env python3
"""
Generate FNA Tree HTML Report

This script creates an expandable HTML tree report showing the FNA tree structure
with statistics for ELIs, rechtsgrundlagen, and services at each node.
"""

import json
import os
import sys
from collections import defaultdict
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Tuple

# Add the current directory to Python path to import from step_1_scraper.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from build_fna_tree import build_fna_tree
from utils import split_rechtsgrundlagen_str
from jinja2 import Environment, FileSystemLoader


@dataclass
class NodeCount:
    eli_count: int
    rechtsgrundlagen_count: int
    services_count: int
    processes_count: int


def load_services_by_rechtsgrundlagen() -> Dict[str, List[str]]:
    """Load services grouped by rechtsgrundlagen."""
    with open('data/raw_services_list.json', 'r', encoding='utf-8') as f:
        raw_services_list = json.load(f)

    services_by_rechtsgrundlagen = {}
    for item in raw_services_list['items']:
        item_id = item['leistung_id']
        rechtsgrundlagen = item['rechtsgrundlagen']
        if rechtsgrundlagen:
            rechtsgrundlagen = split_rechtsgrundlagen_str(rechtsgrundlagen)
            for rechtsgrundlage in rechtsgrundlagen:
                if rechtsgrundlage not in services_by_rechtsgrundlagen:
                    services_by_rechtsgrundlagen[rechtsgrundlage] = []
                services_by_rechtsgrundlagen[rechtsgrundlage].append(item_id)
    return services_by_rechtsgrundlagen


def load_eli_to_rechtsgrundlagen_mapping() -> Dict[str, List[str]]:
    """Load mapping from ELI to rechtsgrundlagen."""
    with open('data/rechtsgrundlage_to_eli_matching.json', 'r', encoding='utf-8') as f:
        rechtsgrundlage_to_eli_matching = json.load(f)
    eli_to_rechtsgrundlagen = {}
    for item in rechtsgrundlage_to_eli_matching['matching_results']:
        eli = item['eli']
        rechtsgrundlagen = item['rechtsgrundlage']
        if eli not in eli_to_rechtsgrundlagen:
            eli_to_rechtsgrundlagen[eli] = []
        eli_to_rechtsgrundlagen[eli].append(rechtsgrundlagen)
    return eli_to_rechtsgrundlagen


def load_elis_for_fna() -> Tuple[Dict[str, List[str]], Dict[str, Dict]]:
    """Load ELIs grouped by FNA code."""
    with open('data/ldml_files_output.json', 'r', encoding='utf-8') as f:
        ldml_files_output = json.load(f)
    elis_for_fna = {}
    norm_data_by_eli = {}

    for item in ldml_files_output['items']:
        eli = item['work_eli']
        norm_data_by_eli[eli] = item
        fna = item['fna']
        fna_first_level = fna.split('-')[0]
        if fna_first_level not in elis_for_fna:
            elis_for_fna[fna_first_level] = []
        if eli not in elis_for_fna[fna_first_level]:
            elis_for_fna[fna_first_level].append(eli)
    return elis_for_fna, norm_data_by_eli


def load_service_details_by_id() -> Dict[str, dict]:
    with open('data/raw_services_list.json', 'r', encoding='utf-8') as f:
        raw_services_list = json.load(f)
    details_by_id = {}
    for item in raw_services_list['items']:
        item_id = item['leistung_id']
        title = item['title']
        details_by_id[item_id] = {"title": title, "leistungsschluessel": item["leistungsschluessel"]}
    return details_by_id


def load_process_details_by_id() -> Dict[str, list]:
    with open('data/raw_processes_list.json', 'r', encoding='utf-8') as f:
        processes = json.load(f)
    details_by_id = defaultdict(list)
    for item in processes['items']:
        item_id = item['id']
        details_by_id[item_id].append(item)
    return details_by_id


def process_fna_node(node: Dict[str, Any], services_by_rechtsgrundlagen: Dict[str, List[str]],
                     elis_for_fna: Dict[str, List[str]],
                     eli_to_rechtsgrundlagen: Dict[str, List[str]], norm_data_by_eli: Dict[str, Any], service_details_by_id, processes: Dict[str, Dict]) -> NodeCount:
    """Process a single FNA node and calculate statistics."""
    node_count = NodeCount(eli_count=0, rechtsgrundlagen_count=0, services_count=0, processes_count=0)
    node['node_count'] = node_count

    if node['code'] in elis_for_fna:
        elis = elis_for_fna[node['code']]
        node['elis'] = elis
        node_count.eli_count = len(elis)

        norms = []
        node_rechtsgrundlagen = []
        for eli in elis:
            doc_title = norm_data_by_eli.get(eli).get('doc_title', None)
            rechtsgrundlagen = []
            if eli in eli_to_rechtsgrundlagen:
                rechtsgrundlagen = eli_to_rechtsgrundlagen[eli]
                node_rechtsgrundlagen.extend(rechtsgrundlagen)
            norms.append({"eli": eli, "doc_title": doc_title, "rechtsgrundlagen": rechtsgrundlagen})

        node['norms'] = norms

        node_rechtsgrundlagen = list(set(node_rechtsgrundlagen))  # Remove duplicates
        node['rechtsgrundlagen'] = node_rechtsgrundlagen

        services = []
        for rg in node_rechtsgrundlagen:
            if rg in services_by_rechtsgrundlagen:
                services.extend(services_by_rechtsgrundlagen[rg])

        services = list(set(services))  # Remove duplicates
        node['services'] = services

        process_count = 0
        for service_id in services:
            service_long_id = service_details_by_id.get(service_id).get('leistungsschluessel', None)
            if service_long_id in processes:
                process_count += 1

        node_count.rechtsgrundlagen_count = len(node['rechtsgrundlagen'])
        node_count.services_count = len(node['services'])
        node_count.processes_count = process_count

    if node['children']:
        for child_node in node['children'].values():
            child_count = process_fna_node(child_node, services_by_rechtsgrundlagen,
                                           elis_for_fna, eli_to_rechtsgrundlagen, norm_data_by_eli, service_details_by_id, processes)
            node_count.eli_count += child_count.eli_count
            node_count.rechtsgrundlagen_count += child_count.rechtsgrundlagen_count
            node_count.services_count += child_count.services_count
            node_count.processes_count += child_count.processes_count

    return node_count


def generate_html_content(tree: Dict[str, Any], total_stats: NodeCount, **kwargs: Any) -> str:
    """Generate the HTML content for the tree report using Jinja2 templates."""

    # Set up Jinja2 environment
    template_dir = os.path.join(os.path.dirname(__file__), 'templates')
    env = Environment(loader=FileSystemLoader(template_dir), extensions=['jinja2.ext.i18n'])
    env.install_null_translations()

    # Get the main template
    template = env.get_template('fna_tree_report.html')

    # Convert NodeCount dataclass to dict for template
    # Render the template
    html_content = template.render(
        tree=tree,
        total_stats=(asdict(total_stats)),
        **kwargs
    )

    return html_content


def main():
    """Main function to generate the HTML report."""
    print("Loading data...")

    # Load all required data
    services_by_rechtsgrundlagen = load_services_by_rechtsgrundlagen()
    elis_for_fna, norm_data_by_eli = load_elis_for_fna()
    eli_to_rechtsgrundlagen = load_eli_to_rechtsgrundlagen_mapping()
    service_details_by_id = load_service_details_by_id()
    processes = load_process_details_by_id()

    print(f"Loaded {len(services_by_rechtsgrundlagen)} rechtsgrundlagen with services")
    print(f"Loaded {len(elis_for_fna)} FNA codes with ELIs")
    print(f"Loaded {len(eli_to_rechtsgrundlagen)} ELI mappings")
    print(f"Loaded {len(service_details_by_id)} services")
    print(f"Loaded {len(processes)} processes")

    # Load FNA mapping and build tree
    with open('fna_mapping.json', 'r', encoding='utf-8') as f:
        fna_mapping = json.load(f)

    print(f"Loaded {len(fna_mapping)} FNA codes")

    # Build the tree
    tree = build_fna_tree(fna_mapping)

    # Process all nodes and calculate statistics
    total_stats = NodeCount(eli_count=0, rechtsgrundlagen_count=0, services_count=0, processes_count=0)
    for node in tree.values():
        node_count = process_fna_node(node, services_by_rechtsgrundlagen,
                                      elis_for_fna, eli_to_rechtsgrundlagen, norm_data_by_eli, service_details_by_id, processes)
        total_stats.eli_count += node_count.eli_count
        total_stats.rechtsgrundlagen_count += node_count.rechtsgrundlagen_count
        total_stats.services_count += node_count.services_count
        total_stats.processes_count += node_count.processes_count

    print(f"Total ELI count: {total_stats.eli_count}")
    print(f"Total rechtsgrundlagen count: {total_stats.rechtsgrundlagen_count}")
    print(f"Total services count: {total_stats.services_count}")

    def get_elis_for_fna_code(fna_code: str) -> List[str]:
        # return only those with services, i.e., with a connected rechtsgrundlage
        elis = elis_for_fna.get(fna_code, [])
        return [eli for eli in elis if eli in eli_to_rechtsgrundlagen]

    def get_norm_title(eli: str) -> str:
        norm = norm_data_by_eli.get(eli, None)
        if not norm:
            return eli
        value = norm.get("doc_title", "")
        if norm.get("short_title", None):
            value += f" ({norm.get('short_title')})"
        if norm.get("internal_short_title", None) and norm["internal_short_title"] != norm.get('short_title', None):
            value += f" ({norm['internal_short_title']})"
        return value

    def get_rechtsgrundlagen_for_norm(eli: str) -> List[str]:
        return eli_to_rechtsgrundlagen.get(eli, [])

    def get_services_by_rechtsgrundlage(rg: str) -> List[dict]:
        service_ids = services_by_rechtsgrundlagen.get(rg, [])
        return [service_details_by_id.get(service_id, None) for service_id in service_ids]

    def get_processes_by_id(service_id: str) -> List[dict]:
        return processes.get(service_id, [])

    def build_process_link(process: dict) -> str:
        process_id = process.get("id")
        version = process.get("version")
        detail_level = process.get("detaillierungsstufe")
        return f"https://fimportal.de/processes/{process_id}/{version}/{detail_level}?resource=process"

    def get_service_count(rechtsgrundlagen: List[str]):
        services = []
        for rg in rechtsgrundlagen:
            services.extend(get_services_by_rechtsgrundlage(rg))
        count = 0
        for service in services:
            proc = get_processes_by_id(service.get('leistungsschluessel'))
            count += len(proc)
        return count

    # Generate HTML report
    print("Generating HTML report...")
    html_content = generate_html_content(tree, total_stats,
                                         get_elis_for_fna_code=get_elis_for_fna_code,
                                         get_norm_title=get_norm_title,
                                         get_rechtsgrundlagen_for_norm=get_rechtsgrundlagen_for_norm,
                                         get_services_by_rechtsgrundlage=get_services_by_rechtsgrundlage,
                                         get_processes_by_id=get_processes_by_id,
                                         build_process_link=build_process_link,
                                         get_service_count=get_service_count
                                         )

    # Save the report
    output_file = 'reports/fna_tree_report.html'
    os.makedirs('reports', exist_ok=True)

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"HTML report generated: {output_file}")


if __name__ == "__main__":
    main()

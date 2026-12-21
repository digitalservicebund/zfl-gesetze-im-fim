#!/usr/bin/env python3
import json
import random
from typing import List, Optional
import sys
import os

# Add the current directory to Python path to import from step_1_scraper.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from step_1_scraper import FIMScraper
from utils import split_rechtsgrundlagen_str


def generate_html_with_real_data():
    """Generate HTML verification file with real data from the scraper"""
    
    # Load the raw services data
    with open('data/leistung-steckbriefe.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    services = data.get('items', [])
    
    # Find services with rechtsgrundlagen
    services_with_rechtsgrundlagen = [
        service for service in services 
        if service.get('rechtsgrundlagen') and service['rechtsgrundlagen'].strip()
    ]
        
    # # Get some random samples
    # if len(services_with_rechtsgrundlagen) > 20:
    #     sample_services = random.sample(services_with_rechtsgrundlagen, 20)
    # else:
    #     sample_services = services_with_rechtsgrundlagen
    
    # Sort by length of rechtsgrundlagen to show variety
    services_with_rechtsgrundlagen.sort(key=lambda x: len(x.get('rechtsgrundlagen', '')), reverse=True)
    
    # Generate test cases from real data
    test_cases = []
    for i, service in enumerate(services_with_rechtsgrundlagen):  # Limit to 15 for readability
        test_cases.append({
            "id": service.get("leistung_id"),
            'title': service.get('title', 'Unknown Service'),
            'input': service.get('rechtsgrundlagen', ''),
            'expected': split_rechtsgrundlagen_str(service.get('rechtsgrundlagen', ''))
        })
    
    # # Add some edge cases
    # edge_cases = [
    #     {'title': 'Empty string', 'input': '', 'expected': [], "id": "empty-string"},
    #     {'title': 'Null value', 'input': None, 'expected': [], "id": "null-value"},
    #     {'title': 'Whitespace only', 'input': '   \n   \n   ', 'expected': [], "id": "whitespace-only"},
    #     {'title': 'Single item', 'input': 'SGB II § 7', 'expected': ['SGB II § 7'], "id": "single-item"},
    #     {'title': 'Multiple semicolons', 'input': 'SGB I § 1;; SGB I § 2;', 'expected': ['SGB I § 1', 'SGB I § 2'], "id": "multiple-semicolons"},
    # ]
    
    # test_cases.extend(edge_cases)
    
    # Generate HTML
    html_content = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Rechtsgrundlagen Parsing Verification - Real Data</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background-color: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            text-align: center;
            margin-bottom: 30px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
            vertical-align: top;
        }}
        th {{
            background-color: #4CAF50;
            color: white;
            font-weight: bold;
        }}
        tr:nth-child(even) {{
            background-color: #f2f2f2;
        }}
        tr:hover {{
            background-color: #e8f5e8;
        }}
        .input-cell {{
            font-family: monospace;
            white-space: pre-wrap;
            max-width: 400px;
            font-size: 12px;
        }}
        .output-cell {{
            font-family: monospace;
        }}
        .output-item {{
            background-color: #e3f2fd;
            padding: 4px 8px;
            margin: 2px 0;
            border-radius: 4px;
            display: inline-block;
            border-left: 3px solid #2196F3;
            font-size: 11px;
        }}
        .empty {{
            color: #999;
            font-style: italic;
        }}
        .stats {{
            background-color: #e8f5e8;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }}
        .service-title {{
            font-weight: bold;
            color: #333;
            margin-bottom: 5px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Rechtsgrundlagen Parsing Verification - Real Data</h1>
        
        <div class="stats">
            <h3>Parsing Statistics</h3>
            <p><strong>Total examples:</strong> <span id="total-examples">{len(test_cases)}</span></p>
            <p><strong>Real services with rechtsgrundlagen:</strong> {len(services_with_rechtsgrundlagen)}</p>
            <p><strong>Total services in dataset:</strong> {len(services)}</p>
        </div>

        <table>
            <thead>
                <tr>
                    <th>Service ID</th>
                    <th>Service Title</th>
                    <th>Input (rechtsgrundlagen)</th>
                    <th>Output (parsed items)</th>
                    <th>Item Count</th>
                </tr>
            </thead>
            <tbody id="parsing-table">
'''

    # Add table rows
    for i, test_case in enumerate(test_cases):
        input_display = test_case['input']
        if input_display is None:
            input_display = '<span class="empty">null</span>'
        elif input_display == '':
            input_display = '<span class="empty">empty string</span>'
        else:
            input_display = input_display.replace('\n', '<mark>\\n</mark><br>')
        
        output_html = ''
        if test_case['expected']:
            for item in test_case['expected']:
                output_html += f'<div class="output-item">{item}</div>'
        else:
            output_html = '<span class="empty">[] (empty)</span>'
        
        html_content += f'''
                <tr>
                    <td>{test_case['id']}</td>
                    <td><div class="service-title">{test_case['title']}</div></td>
                    <td class="input-cell">{input_display}</td>
                    <td class="output-cell">{output_html}</td>
                    <td>{len(test_case['expected'])}</td>
                </tr>'''

    html_content += '''
            </tbody>
        </table>
    </div>
</body>
</html>'''
    
    # Write the HTML file
    filename = 'verify_parsing_real_data.html'
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"Generated verification HTML {filename} with {len(test_cases)} real examples")
    print(f"Found {len(services_with_rechtsgrundlagen)} services with rechtsgrundlagen out of {len(services)} total services")

if __name__ == "__main__":
    generate_html_with_real_data() 
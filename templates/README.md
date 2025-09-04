# FNA Tree Report Templates

This directory contains Jinja2 templates for generating the FNA tree structure HTML report.

## Template Structure

### `fna_tree_report.html`
The main template that renders the complete HTML report. It includes:
- HTML structure and metadata
- Summary statistics section
- Interactive controls
- Tree container
- JavaScript functionality

### `tree_node.html`
A modular template for rendering individual tree nodes. It includes:
- Jinja2 macro for recursive node rendering
- Node content with code, description, and statistics
- Expandable/collapsible functionality
- Child node rendering

### `styles.css`
External CSS file containing all styling for the report:
- Layout and typography
- Tree node styling
- Interactive elements
- Responsive design
- Color schemes and badges

## Usage

The templates are used by `generate_fna_tree_html_report.py` to create a static HTML report. The Python script:

1. Loads the Jinja2 environment with the templates directory
2. Processes FNA tree data and calculates statistics
3. Renders the main template with the processed data
4. Generates a complete HTML file

## Benefits of Templating

- **Separation of Concerns**: HTML structure is separated from Python logic
- **Maintainability**: Easy to modify styling and layout without touching Python code
- **Reusability**: Templates can be reused for different data sets
- **Modularity**: Components are broken into logical, reusable pieces
- **Readability**: Cleaner, more organized code structure

## Template Variables

The main template expects the following variables:

- `tree`: Dictionary containing the FNA tree structure
- `total_stats`: Dictionary with summary statistics (eli_count, rechtsgrundlagen_count, services_count)

Each tree node contains:
- `code`: FNA code
- `description`: Human-readable description
- `children`: Dictionary of child nodes
- `node_count`: Statistics for the node and its children
- `elis`: List of associated ELIs (if any)
- `rechtsgrundlagen`: List of associated rechtsgrundlagen (if any)
- `services`: List of associated services (if any) 
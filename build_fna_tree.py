#!/usr/bin/env python3
"""
Build FNA Tree Structure

This script reads the FNA mapping JSON file and builds a hierarchical tree structure
based on prefix relationships. For example, "2" -> "20" -> "200" creates a tree
where each code is a child of its prefix.
"""

import json
from typing import Dict, List, Any


def build_fna_tree(fna_mapping: Dict[str, str]) -> Dict[str, Any]:
    """
    Build a hierarchical tree structure from FNA mapping based on prefixes.
    
    Args:
        fna_mapping: Dictionary mapping FNA codes to their descriptions
        
    Returns:
        Dictionary representing the tree structure
    """
    # Sort codes by length to ensure parents are processed before children
    sorted_codes = sorted(fna_mapping.keys(), key=len)
    
    # Initialize tree structure
    tree = {}
    
    # Track all nodes for easy lookup
    all_nodes = {}
    
    for code in sorted_codes:
        description = fna_mapping[code]
        
        # Create node
        node = {
            "code": code,
            "description": description,
            "children": {}
        }
        
        # Find parent by looking for the longest prefix that exists
        parent_code = None
        for i in range(len(code) - 1, 0, -1):
            potential_parent = code[:i]
            if potential_parent in fna_mapping:
                parent_code = potential_parent
                break
        
        if parent_code:
            # Add to parent's children
            if parent_code in all_nodes:
                all_nodes[parent_code]["children"][code] = node
        else:
            # This is a root node
            tree[code] = node
        
        # Add to all_nodes for future reference
        all_nodes[code] = node
    
    return tree


def print_tree(tree: Dict[str, Any], indent: int = 0) -> None:
    """
    Print the tree structure in a readable format.
    
    Args:
        tree: Tree structure to print
        indent: Current indentation level
    """
    for code, node in sorted(tree.items()):
        print("  " * indent + f"{code}: {node['description']}")
        if node['children']:
            print_tree(node['children'], indent + 1)


def save_tree_to_json(tree: Dict[str, Any], filename: str) -> None:
    """
    Save the tree structure to a JSON file.
    
    Args:
        tree: Tree structure to save
        filename: Output filename
    """
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(tree, f, ensure_ascii=False, indent=2)


def main():
    """Main function to build and save the FNA tree."""
    # Load the FNA mapping
    with open('fna_mapping.json', 'r', encoding='utf-8') as f:
        fna_mapping = json.load(f)
    
    print(f"Loaded {len(fna_mapping)} FNA codes")
    
    # Build the tree
    tree = build_fna_tree(fna_mapping)
    
    # Print the tree structure
    print("\nFNA Tree Structure:")
    print("=" * 50)
    print_tree(tree)
    
    # Save to JSON file
    output_filename = 'fna_tree.json'
    save_tree_to_json(tree, output_filename)
    print(f"\nTree structure saved to {output_filename}")
    
    # Print some statistics
    def count_nodes(node_dict):
        count = len(node_dict)
        for node in node_dict.values():
            count += count_nodes(node['children'])
        return count
    
    total_nodes = count_nodes(tree)
    print(f"Total nodes in tree: {total_nodes}")
    print(f"Root nodes: {len(tree)}")


if __name__ == "__main__":
    main()




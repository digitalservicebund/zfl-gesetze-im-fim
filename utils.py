from typing import Optional, List


def split_rechtsgrundlagen_str(rechtsgrundlagen: Optional[str]) -> List[str]:
        """Split legal basis entities by splitting the source string on newlines and semicolons"""
        # TODO check case 102837984
        if not rechtsgrundlagen:
            return []

        # Split by newlines first, then by semicolons
        items = []
        lines = rechtsgrundlagen.split('\n')

        for line in lines:
            # Split each line by semicolon
            line_items = line.split(';')
            for item in line_items:
                # Clean up whitespace and filter out empty items
                cleaned_item = item.strip()
                if cleaned_item and not "gesetze-im-internet.de" in cleaned_item:
                    items.append(cleaned_item)

        return items

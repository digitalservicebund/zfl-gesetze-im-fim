import logging
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from datetime import datetime
from logging import getLogger
from typing import Optional
from dataclasses import asdict, dataclass
import json


logging.basicConfig(level=logging.INFO)
logger = getLogger(__name__)



@dataclass
class MainFileData:
    doc_title: str
    short_title: str
    internal_short_title: Optional[str]
    inkraft: Optional[str]
    ausserkraft: Optional[str]
    fna: Optional[str]
    work_eli: Optional[str]
    manifestation_eli: Optional[str]


EXTRACTED_DIR = Path("data/gii/extracted")
OUTPUT_PATH = Path("data/gii/main_files.json")


def _text(parent: ET.Element, tag: str) -> Optional[str]:
    el = parent.find(tag)
    if el is None:
        return None
    text = "".join(el.itertext()).strip()
    return text or None


def parse_main_file(xml_path: Path) -> Optional[MainFileData]:
    """Parse the metadata of the main <norm> (the first one) of a GII XML file.

    The GII XML format carries no in-force dates, FNA or ELI, so those are None.
    """
    root = ET.parse(xml_path).getroot()
    norm = root.find("norm")
    meta = norm.find("metadaten") if norm is not None else None
    if meta is None:
        return None

    jurabk = _text(meta, "jurabk")
    kurzue = _text(meta, "kurzue")
    langue = _text(meta, "langue")
    return MainFileData(
        doc_title=langue or kurzue or jurabk or "",
        short_title=jurabk or kurzue or "",
        internal_short_title=_text(meta, "amtabk"),
        inkraft=None,  # not present in GII XML
        ausserkraft=None,  # not present in GII XML
        fna=None,  # not present in GII XML
        work_eli=None,  # not present in GII XML
        manifestation_eli=None,  # not present in GII XML
    )


def main() -> None:
    items = []
    for xml_path in sorted(EXTRACTED_DIR.rglob("*.xml")):
        try:
            data = parse_main_file(xml_path)
        except ET.ParseError as e:
            logger.error("Could not parse %s: %s", xml_path, e)
            continue
        if data is None:
            logger.warning("No main metadata in %s", xml_path)
            continue
        items.append({"path": str(xml_path), **asdict(data)})

    output = {
        "items": items,
        "total": len(items),
        "export_timestamp": datetime.now().isoformat(),
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    logger.info("Wrote %d entries to %s", len(items), OUTPUT_PATH)


if __name__ == "__main__":
    main()

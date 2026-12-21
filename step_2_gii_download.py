#!/usr/bin/env python3
"""Download and extract archives listed in a Gesetze-im-Internet TOC XML.

By default, this script reads `gesetze-im-internet.de-data/gii-toc.xml`,
downloads the first 100 `<link>` entries, and extracts each downloaded ZIP file.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import zipfile


TOC_URL = "https://www.gesetze-im-internet.de/gii-toc.xml"
DEFAULT_OUTPUT = Path("data") / Path("gii")
TOC_PATH = DEFAULT_OUTPUT / "gii-toc.xml"


def parse_links(toc_path: Path, limit: int) -> list[str]:
    """Parse the first `limit` links from the TOC XML in order."""
    links: list[str] = []
    for _, elem in ET.iterparse(toc_path, events=("end",)):
        if elem.tag == "link" and elem.text:
            link = elem.text.strip()
            if link:
                links.append(link)
                if limit and len(links) >= limit:
                    break
        elem.clear()
    return links


def safe_archive_name(url: str, index: int) -> str:
    """Create a deterministic file name from the URL."""
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    base = parts[-2] if len(parts) >= 2 else f"item-{index:03d}"
    return f"{index:03d}-{base}.zip"


def download_file(url: str, dest_path: Path, retries: int = 3, timeout: int = 30) -> None:
    """Download one file with simple retry logic."""
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with urlopen(url, timeout=timeout) as response, dest_path.open("wb") as out_file:
                shutil.copyfileobj(response, out_file)
            return
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)
    raise RuntimeError(f"download failed after {retries} retries: {url}") from last_error


def is_within_directory(directory: Path, target: Path) -> bool:
    """Prevent zip-slip by ensuring extracted paths stay inside target directory."""
    directory = directory.resolve()
    target = target.resolve()
    return str(target).startswith(str(directory) + "/") or target == directory


def safe_extract_zip(zip_path: Path, extract_to: Path) -> None:
    """Extract zip safely by validating each member destination path."""
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            out_path = extract_to / member.filename
            if not is_within_directory(extract_to, out_path):
                raise RuntimeError(f"unsafe archive member path: {member.filename}")
        zf.extractall(extract_to)


def process_links(links: Iterable[str], output_dir: Path) -> tuple[int, int]:
    """Download and extract all links; return (ok_count, fail_count)."""
    downloads_dir = output_dir / "archives"
    extracted_dir = output_dir / "extracted"
    downloads_dir.mkdir(parents=True, exist_ok=True)
    extracted_dir.mkdir(parents=True, exist_ok=True)

    ok_count = 0
    fail_count = 0

    for idx, url in enumerate(links, start=1):
        archive_name = safe_archive_name(url, idx)
        archive_path = downloads_dir / archive_name
        destination = extracted_dir / archive_name.removesuffix(".zip")
        destination.mkdir(parents=True, exist_ok=True)

        print(f"[{idx:03d}] Downloading {url}")
        try:
            download_file(url, archive_path)
            safe_extract_zip(archive_path, destination)
            print(f"      Extracted -> {destination}")
            ok_count += 1
        except Exception as exc:  # Keep going for remaining files.
            fail_count += 1
            print(f"      ERROR: {exc}", file=sys.stderr)

    return ok_count, fail_count


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download and extract files listed in gii-toc.xml (default: first 100)."
    )
    parser.add_argument(
        "--refresh-toc",
        action="store_true",
        help="Re-download the TOC even if it already exists locally",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Number of links to process from the top of the TOC (default: 0)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output directory for archives and extracted files",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    # Step 1: download the TOC.
    if args.refresh_toc or not TOC_PATH.exists():
        TOC_PATH.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading TOC {TOC_URL}")
        try:
            download_file(TOC_URL, TOC_PATH)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    else:
        print(f"Using existing TOC {TOC_PATH} (use --refresh-toc to re-download)")

    links = parse_links(TOC_PATH, args.limit)
    if not links:
        print("No links found in TOC.", file=sys.stderr)
        return 1

    print(f"Found {len(links)} links. Processing...")
    ok_count, fail_count = process_links(links, args.output)
    print(f"Done. Success: {ok_count}, Failed: {fail_count}")

    return 0 if ok_count > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())


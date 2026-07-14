#!/usr/bin/env python3
"""
NBU Params Auto-Parser
======================
Scrapes the NBU non-banking reporting taxonomy page and downloads all
parameter files (excluding .xsd schemas) organized by report code.

Usage:
    python nbu_parser.py [--output-dir DIR] [--dry-run]

Output structure:
    NBU_Params (DD.MM.YYYY)/
    ├── FR0/
    │   ├── Registry_FR0.xlsx
    │   ├── F061.xlsx
    │   ├── Description_FR0.docx
    │   └── Controls_FR0.docx
    ├── IR6/
    │   └── ...
    └── ...
"""

import argparse
import os
import sys
import time
import logging
from datetime import datetime
from urllib.parse import urljoin, urlparse, unquote

import requests
from bs4 import BeautifulSoup

# ──────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────

PAGE_URL = "https://bank.gov.ua/ua/statistic/nbureport/statreport-nonbanking/files-rules"
BASE_URL = "https://bank.gov.ua"

SKIP_EXTENSIONS = {".xsd"}

REQUEST_TIMEOUT = 30        # seconds
DELAY_BETWEEN_DOWNLOADS = 0.3  # seconds — be polite to the server
MAX_RETRIES = 3

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

# ──────────────────────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("nbu_parser")

# ──────────────────────────────────────────────────────────────
# Core functions
# ──────────────────────────────────────────────────────────────


def fetch_page(url: str) -> str:
    """Fetch the HTML content of the taxonomy page."""
    log.info("Fetching page: %s", url)
    resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    log.info("Page fetched OK (%d bytes)", len(resp.content))
    return resp.text


def parse_table(html: str) -> list[dict]:
    """
    Parse the HTML table and extract report data.

    Returns a list of dicts:
        {
            "code": "IR6",
            "name": "Дані про операції перестрахування",
            "files": [
                {"url": "https://...", "filename": "Registry_IR6.xlsx"},
                ...
            ]
        }
    """
    soup = BeautifulSoup(html, "lxml")

    # Find the main data table — it's the one with the taxonomy data
    tables = soup.find_all("table")
    if not tables:
        log.error("No tables found on the page!")
        sys.exit(1)

    # Use the first table (there's typically one data table)
    table = tables[0]
    rows = table.find_all("tr")

    if not rows:
        log.error("No rows found in the table!")
        sys.exit(1)

    reports = []
    for row in rows:
        cells = row.find_all("td")
        if not cells:
            continue  # skip header rows with <th>

        if len(cells) < 7:
            log.warning("Skipping row with %d cells (expected 7-8)", len(cells))
            continue

        # Column 0: Report code
        code = cells[0].get_text(strip=True)
        if not code:
            continue

        # Skip the pseudo-header row (uses <td> instead of <th>)
        if code == "Код файла":
            continue

        # Column 1: Report name
        name = cells[1].get_text(strip=True).strip('\u201c').strip('\u201d').strip('"')

        # Collect download links from all data columns EXCEPT:
        #   - columns 0-2 (code, name, periodicity)
        #   - the LAST column (schema .xsd)
        # This handles both 8-cell rows (normal) and 7-cell rows
        # (missing Description/Правила column).
        data_columns = cells[3:-1]  # everything between metadata and .xsd

        files = []
        seen_urls = set()

        for cell in data_columns:
            links = cell.find_all("a", href=True)
            for link in links:
                href = link["href"]
                # Resolve relative URLs
                full_url = urljoin(BASE_URL, href)

                # Check extension — strip query params first
                parsed_path = urlparse(full_url).path
                _, ext = os.path.splitext(parsed_path)
                ext_lower = ext.lower()

                if ext_lower in SKIP_EXTENSIONS:
                    continue

                # Only download known file types
                if ext_lower not in {".xlsx", ".docx", ".xls", ".doc", ".pdf", ".csv"}:
                    log.debug("Skipping non-file link: %s", full_url)
                    continue

                # Deduplicate within the same report
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                # Extract filename from URL path
                filename = unquote(os.path.basename(parsed_path))

                files.append({
                    "url": full_url,
                    "filename": filename,
                })

        reports.append({
            "code": code,
            "name": name,
            "files": files,
        })

    log.info("Parsed %d report codes from the table", len(reports))
    return reports


def download_file(url: str, filepath: str, retries: int = MAX_RETRIES) -> bool:
    """
    Download a file from the given URL to the specified filepath.
    Returns True on success, False on failure.
    """
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, stream=True)
            resp.raise_for_status()

            with open(filepath, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)

            size_kb = os.path.getsize(filepath) / 1024
            log.info("  ✓ Downloaded: %s (%.1f KB)", os.path.basename(filepath), size_kb)
            return True

        except requests.RequestException as e:
            log.warning(
                "  ✗ Attempt %d/%d failed for %s: %s",
                attempt, retries, os.path.basename(filepath), e
            )
            if attempt < retries:
                wait = 2 ** attempt
                log.info("    Retrying in %ds...", wait)
                time.sleep(wait)

    return False


def resolve_filename(folder: str, filename: str) -> str:
    """
    Resolve filename conflicts by appending (1), (2), etc.
    """
    filepath = os.path.join(folder, filename)
    if not os.path.exists(filepath):
        return filepath

    name, ext = os.path.splitext(filename)
    counter = 1
    while True:
        new_name = f"{name} ({counter}){ext}"
        new_path = os.path.join(folder, new_name)
        if not os.path.exists(new_path):
            return new_path
        counter += 1


def run_parser(output_dir: str, dry_run: bool = False):
    """Main parser workflow."""
    # Step 1: Fetch the page
    html = fetch_page(PAGE_URL)

    # Step 2: Parse the table
    reports = parse_table(html)

    if not reports:
        log.error("No reports found! The page structure may have changed.")
        sys.exit(1)

    # Step 3: Create date-stamped root folder
    date_str = datetime.now().strftime("%d.%m.%Y")
    root_folder = os.path.join(output_dir, f"NBU_Params ({date_str})")

    log.info("=" * 60)
    log.info("Output folder: %s", root_folder)
    log.info("Total report codes: %d", len(reports))
    total_files = sum(len(r["files"]) for r in reports)
    log.info("Total files to download: %d", total_files)
    log.info("=" * 60)

    if dry_run:
        log.info("[DRY RUN] Listing what would be downloaded:")
        for report in reports:
            log.info("\n📁 %s (%s) — %d files", report["code"], report["name"], len(report["files"]))
            for f in report["files"]:
                log.info("   📄 %s", f["filename"])
        log.info("\n[DRY RUN] No files downloaded.")
        return

    os.makedirs(root_folder, exist_ok=True)

    # Step 4: Download files for each report
    stats = {"downloaded": 0, "failed": 0, "skipped": 0}

    for report in reports:
        code = report["code"]
        report_folder = os.path.join(root_folder, code)
        os.makedirs(report_folder, exist_ok=True)

        log.info("\n📁 %s — %s (%d files)", code, report["name"], len(report["files"]))

        for file_info in report["files"]:
            filepath = resolve_filename(report_folder, file_info["filename"])

            success = download_file(file_info["url"], filepath)
            if success:
                stats["downloaded"] += 1
            else:
                stats["failed"] += 1
                log.error("  ✗ FAILED: %s", file_info["filename"])

            time.sleep(DELAY_BETWEEN_DOWNLOADS)

    # Step 5: Print summary
    log.info("\n" + "=" * 60)
    log.info("DOWNLOAD COMPLETE")
    log.info("=" * 60)
    log.info("  Downloaded: %d files", stats["downloaded"])
    log.info("  Failed:     %d files", stats["failed"])
    log.info("  Output:     %s", root_folder)
    log.info("=" * 60)

    if stats["failed"] > 0:
        log.warning("Some files failed to download. Re-run the script to retry.")


# ──────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="NBU Params Auto-Parser — downloads all taxonomy files from bank.gov.ua"
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory where the date-stamped folder will be created (default: current dir)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse the page and list files without downloading"
    )
    args = parser.parse_args()

    run_parser(output_dir=args.output_dir, dry_run=args.dry_run)


if __name__ == "__main__":
    main()

"""
Verify RailPulse passenger station mappings against a local NaPTAN
XML reference dataset.

The source dataset is supplied by the Department for Transport under
the Open Government Licence v3.0.

This utility operates offline and does not modify either the source
dataset or the RailPulse reference mappings.

Usage:
    PYTHONPATH=src python scripts/verify_location_reference.py \
        data/reference/naptan/rail_YYYY-MM-DD.xml
"""

import argparse
import hashlib
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from railpulse.data.location_reference import (
    REFERENCE_VERSION,
    TIPLOC_TO_CRS,
)


def local_name(tag: str) -> str:
    """Return an XML element name without its namespace."""
    return tag.rsplit("}", 1)[-1]


def load_reference(path: Path):
    """Extract TIPLOC-to-CRS relationships from NaPTAN XML."""
    root = ET.parse(path).getroot()

    if local_name(root.tag) != "NaPTAN":
        raise ValueError("Input is not a NaPTAN XML document")

    reference = defaultdict(set)

    for element in root.iter():
        if local_name(element.tag) != "AnnotatedRailRef":
            continue

        fields = {
            local_name(child.tag):
            (child.text or "").strip().upper()
            for child in element
        }

        tiploc = fields.get("TiplocRef", "")
        crs = fields.get("CrsRef", "")

        if tiploc and crs:
            reference[tiploc].add(crs)

    if not reference:
        raise ValueError(
            "No TIPLOC-to-CRS mappings found in the supplied XML"
        )

    return reference, root.attrib


def sha256_file(path: Path) -> str:
    """Calculate the source file checksum."""
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Verify RailPulse passenger station reference mappings "
            "against a local NaPTAN XML dataset."
        )
    )

    parser.add_argument(
        "reference_file",
        type=Path,
        help="Path to the downloaded NaPTAN XML file",
    )

    args = parser.parse_args()
    path = args.reference_file

    try:
        reference, metadata = load_reference(path)
        checksum = sha256_file(path)

    except (OSError, ET.ParseError, ValueError) as exc:
        print(f"Verification error: {exc}", file=sys.stderr)
        return 2

    print("RailPulse location reference verification")
    print("=" * 65)
    print(f"Reference version: {REFERENCE_VERSION}")
    print(f"Source file: {path.name}")
    print(f"SHA-256: {checksum}")
    print(f"Source revision: {metadata.get('RevisionNumber', 'Unknown')}")
    print(f"Schema version: {metadata.get('SchemaVersion', 'Unknown')}")
    print(
        "Source modification date: "
        f"{metadata.get('ModificationDateTime', 'Unknown')}"
    )
    print(f"Source TIPLOCs: {len(reference)}")
    print()

    counts = {
        "MATCH": 0,
        "AMBIGUOUS": 0,
        "MISMATCH": 0,
        "NOT FOUND": 0,
    }

    print(
        f"{'TIPLOC':<12}"
        f"{'RailPulse':<12}"
        f"{'NaPTAN':<20}"
        "Status"
    )
    print("-" * 65)

    for tiploc, expected in TIPLOC_TO_CRS.items():
        candidates = reference.get(tiploc, set())

        if not candidates:
            status = "NOT FOUND"
        elif candidates == {expected}:
            status = "MATCH"
        elif expected in candidates:
            status = "AMBIGUOUS"
        else:
            status = "MISMATCH"

        counts[status] += 1

        print(
            f"{tiploc:<12}"
            f"{expected:<12}"
            f"{', '.join(sorted(candidates)) or '-':<20}"
            f"{status}"
        )

    print()
    print("Summary")
    print("-" * 30)

    for status, count in counts.items():
        print(f"{status:<15} {count}")

    failures = len(TIPLOC_TO_CRS) - counts["MATCH"]

    print()
    print(f"Total mappings: {len(TIPLOC_TO_CRS)}")
    print(f"Verification failures: {failures}")

    if failures:
        print("Reference verification FAILED.")
        return 1

    print("All reference mappings independently verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
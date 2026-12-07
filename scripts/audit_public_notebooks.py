import argparse
import json
import re
from pathlib import Path

import nbformat


PATTERNS = {
    "railway_rid": re.compile(
        r"\b20\d{13}\b"
    ),
    "absolute_local_path": re.compile(
        r"/(?:home|Users|mnt|media|root|tmp)/"
        r"|[A-Za-z]:\\Users\\",
        re.IGNORECASE,
    ),
    "credential_literal": re.compile(
        r"""(?:api[_-]?key|password|secret|token|authorization)"""
        r"""\s*[:=]\s*["'][^"'\n]+["']""",
        re.IGNORECASE,
    ),
    "attachment_reference": re.compile(
        r"attachment:",
        re.IGNORECASE,
    ),
    "possible_empirical_comment": re.compile(
        r"(?:#|^\s*['\"]{3}).*"
        r"(?:\b\d+\.\d+\b|\d+(?:\.\d+)?%)",
        re.IGNORECASE,
    ),
}


def source_text(cell):
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def scan_text(text, location):
    findings = []

    for line_number, line in enumerate(
        text.splitlines(), start=1
    ):
        for category, pattern in PATTERNS.items():
            if pattern.search(line):
                findings.append(
                    (category, location, line_number, line.strip())
                )

    return findings


def audit_notebook(path):
    notebook = json.loads(
        path.read_text(encoding="utf-8")
    )

    nbformat.validate(nbformat.from_dict(notebook))

    findings = []

    print("\n" + "=" * 80)
    print(path.name)
    print("=" * 80)

    metadata = notebook.get("metadata", {})

    print("\nNotebook metadata:")
    print(json.dumps(metadata, indent=2))

    if set(metadata) - {"kernelspec", "language_info"}:
        raise ValueError(
            f"{path.name}: unexpected notebook metadata"
        )

    findings.extend(
        scan_text(
            json.dumps(metadata, indent=2),
            "notebook metadata",
        )
    )

    for index, cell in enumerate(notebook["cells"]):

        if cell.get("outputs"):
            raise ValueError(
                f"{path.name}: saved output in cell {index}"
            )

        if "attachments" in cell:
            raise ValueError(
                f"{path.name}: attachment in cell {index}"
            )

        if cell.get("execution_count") is not None:
            raise ValueError(
                f"{path.name}: execution count in cell {index}"
            )

        cell_metadata = cell.get("metadata", {})

        if set(cell_metadata) - {"tags"}:
            raise ValueError(
                f"{path.name}: unexpected metadata "
                f"in cell {index}"
            )

        if cell_metadata:
            print(
                f"\nCell {index} metadata: "
                f"{json.dumps(cell_metadata)}"
            )

        findings.extend(
            scan_text(
                json.dumps(cell_metadata, indent=2),
                f"cell {index} metadata",
            )
        )

        findings.extend(
            scan_text(
                source_text(cell),
                f"cell {index} [{cell['cell_type']}]",
            )
        )

    print("\nSource and metadata findings:")

    for category, location, line_number, line in findings:
        print(
            f"  {category}: {location}, "
            f"line {line_number}"
        )

        if category == "credential_literal":
            print("    [Potential credential redacted]")
        else:
            print(f"    {line}")

    if not findings:
        print("  None")

    print(f"\nTotal findings: {len(findings)}")
    print("Structural checks: PASS")

    return len(findings)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--notebook-dir",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    paths = sorted(
        args.notebook_dir.glob("*.ipynb")
    )

    if not paths:
        raise RuntimeError("No notebooks found")

    total_findings = 0

    for path in paths:
        total_findings += audit_notebook(path)

    print("\n" + "=" * 80)
    print("AUDIT SUMMARY")
    print("=" * 80)
    print(f"Notebooks validated: {len(paths)}")
    print(f"Potential findings: {total_findings}")
    print("Saved outputs: 0")
    print("Attachments: 0")
    print("All structural checks passed.")
    print("Potential findings require manual interpretation.")


if __name__ == "__main__":
    main()
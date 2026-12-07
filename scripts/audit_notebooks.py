"""Inventory notebook outputs before public repository release."""

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_DIR = PROJECT_ROOT / "notebooks"

PATTERNS = {
    "railway_rid": re.compile(r"\b20\d{13}\b"),
    "raw_api_fields": re.compile(
        r"\b(serviceDetails|serviceMetrics|"
        r"scheduled_arrival|actual_arrival|"
        r"late_canc_reason|tiploc|"
        r"trainId|serviceAttributesDetails)\b",
        re.IGNORECASE,
    ),
    "credential_reference": re.compile(
        r"\b(api[_-]?key|password|secret|"
        r"authorization|credentials|token)\b",
        re.IGNORECASE,
    ),
}


def as_text(value):
    if isinstance(value, list):
        return "".join(str(item) for item in value)

    return str(value or "")


def classify_text(text):
    return [
        name
        for name, pattern in PATTERNS.items()
        if pattern.search(text)
    ]


def inspect_outputs(outputs):
    formats = set()
    text_parts = []

    for output in outputs:
        output_type = output.get("output_type", "unknown")

        if output_type == "stream":
            formats.add("stream")
            text_parts.append(as_text(output.get("text")))

        elif output_type == "error":
            formats.add("error")
            text_parts.append(as_text(output.get("traceback")))

        for mime_type, value in output.get("data", {}).items():
            formats.add(mime_type)

            if not mime_type.startswith("image/"):
                text_parts.append(as_text(value))

    size = len(
        json.dumps(outputs, ensure_ascii=False).encode("utf-8")
    )

    return formats, size, "\n".join(text_parts)


def audit_notebook(path):
    notebook = json.loads(path.read_text(encoding="utf-8"))

    print(f"\n{'=' * 100}")
    print(path.relative_to(PROJECT_ROOT))
    print(f"{'=' * 100}")

    total_outputs = 0
    total_bytes = 0
    flagged_cells = 0

    for index, cell in enumerate(notebook.get("cells", [])):
        source = as_text(cell.get("source"))
        source_flags = classify_text(source)

        outputs = cell.get("outputs", [])

        if not outputs and not source_flags:
            continue

        formats, size, output_text = inspect_outputs(outputs)
        output_flags = classify_text(output_text)

        if outputs:
            total_outputs += 1
            total_bytes += size

        if source_flags or output_flags:
            flagged_cells += 1

        print(
            f"Cell {index:03d} | "
            f"{cell.get('cell_type', 'unknown'):8s} | "
            f"{size / 1024:8.1f} KB"
        )

        if formats:
            print(f"  Formats: {', '.join(sorted(formats))}")

        if source_flags:
            print(f"  Source flags: {', '.join(source_flags)}")

        if output_flags:
            print(f"  Output flags: {', '.join(output_flags)}")

    print("\nSummary:")
    print(f"  Cells with outputs: {total_outputs}")
    print(f"  Total output size: {total_bytes / 1024:.1f} KB")
    print(f"  Flagged cells: {flagged_cells}")


def main():
    notebooks = sorted(NOTEBOOK_DIR.rglob("*.ipynb"))

    notebooks = [
        path for path in notebooks
        if ".ipynb_checkpoints" not in path.parts
    ]

    print(f"Notebooks found: {len(notebooks)}")

    for path in notebooks:
        audit_notebook(path)


if __name__ == "__main__":
    main()
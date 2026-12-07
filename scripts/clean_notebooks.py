import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_DIR = PROJECT_ROOT / "notebooks"

ALLOWED_MIME_TYPES = {
    "text/plain",
    "image/png",
}

ALLOWED_OUTPUT_TYPES = {
    "stream",
    "display_data",
    "execute_result",
}

ALLOWED_NOTEBOOK_METADATA = {
    "kernelspec",
    "language_info",
}

ALLOWED_CELL_METADATA = {
    "tags",
}


def fingerprint(value):
    payload = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def source_text(cell):
    source = cell.get("source", "")

    if isinstance(source, list):
        return "".join(source)

    return source


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_snapshot(notebook):
    return [
        (
            cell["cell_type"],
            source_text(cell),
        )
        for cell in notebook["cells"]
    ]


def count_outputs(notebook):
    return sum(
        len(cell.get("outputs", []))
        for cell in notebook["cells"]
    )


def count_mime_types(notebook):
    counts = Counter()

    for cell in notebook["cells"]:
        for output in cell.get("outputs", []):
            counts.update(output.get("data", {}).keys())

    return counts


def clean_output(output):
    output_type = output.get("output_type")

    if output_type not in ALLOWED_OUTPUT_TYPES:
        raise ValueError(
            f"Unexpected retained output type: {output_type}"
        )

    if output_type == "stream":
        return {
            "output_type": "stream",
            "name": output["name"],
            "text": deepcopy(output["text"]),
        }

    data = {
        mime_type: deepcopy(value)
        for mime_type, value in output.get("data", {}).items()
        if mime_type in ALLOWED_MIME_TYPES
    }

    if not data:
        raise ValueError(
            "Retained output has no permitted MIME representation"
        )

    cleaned = {
        "output_type": output_type,
        "data": data,
        "metadata": {},
    }

    if output_type == "execute_result":
        cleaned["execution_count"] = None

    return cleaned


def verify_manifest_entry(notebook, entry, filename):
    if fingerprint(notebook) != entry["notebook_sha256"]:
        raise ValueError(
            f"{filename}: notebook fingerprint mismatch. "
            "The notebook has changed since manifest generation."
        )

    selections = defaultdict(list)
    seen = set()

    for record in entry["retained_outputs"]:

        cell_index = record["cell_index"]
        output_index = record["output_index"]

        key = (cell_index, output_index)

        if key in seen:
            raise ValueError(
                f"{filename}: duplicate selection {key}"
            )

        seen.add(key)

        if not 0 <= cell_index < len(notebook["cells"]):
            raise IndexError(
                f"{filename}: invalid cell index {cell_index}"
            )

        cell = notebook["cells"][cell_index]

        if cell["cell_type"] != "code":
            raise ValueError(
                f"{filename}: selected cell is not executable"
            )

        if fingerprint(source_text(cell)) != record["source_sha256"]:
            raise ValueError(
                f"{filename}: source fingerprint mismatch "
                f"at cell {cell_index}"
            )

        outputs = cell.get("outputs", [])

        if not 0 <= output_index < len(outputs):
            raise IndexError(
                f"{filename}: invalid output index {key}"
            )

        output = outputs[output_index]

        if fingerprint(output) != record["output_sha256"]:
            raise ValueError(
                f"{filename}: output fingerprint mismatch at {key}"
            )

        selections[cell_index].append(output_index)

    return {
        index: sorted(indices)
        for index, indices in selections.items()
    }


def clean_notebook(notebook, selections):
    cleaned = deepcopy(notebook)

    cleaned["metadata"] = {
        key: value
        for key, value in cleaned.get("metadata", {}).items()
        if key in ALLOWED_NOTEBOOK_METADATA
    }

    for index, cell in enumerate(cleaned["cells"]):

        cell["metadata"] = {
            key: value
            for key, value in cell.get("metadata", {}).items()
            if key in ALLOWED_CELL_METADATA
        }

        cell.pop("attachments", None)

        if cell["cell_type"] != "code":
            continue

        original_outputs = cell.get("outputs", [])

        cell["outputs"] = [
            clean_output(original_outputs[output_index])
            for output_index in selections.get(index, [])
        ]

        cell["execution_count"] = None

    return cleaned


def validate_cleaned_notebook(
    original,
    cleaned,
    expected_outputs,
):
    if source_snapshot(original) != source_snapshot(cleaned):
        raise ValueError("Notebook source was modified")

    if count_outputs(cleaned) != expected_outputs:
        raise ValueError("Unexpected retained output count")

    if set(cleaned["metadata"]) - ALLOWED_NOTEBOOK_METADATA:
        raise ValueError("Unexpected notebook metadata")

    for cell in cleaned["cells"]:

        if "attachments" in cell:
            raise ValueError("Notebook attachment retained")

        if set(cell["metadata"]) - ALLOWED_CELL_METADATA:
            raise ValueError("Unexpected cell metadata")

        if cell["cell_type"] != "code":
            continue

        if cell["execution_count"] is not None:
            raise ValueError("Execution count was retained")

        for output in cell["outputs"]:

            if output["output_type"] not in ALLOWED_OUTPUT_TYPES:
                raise ValueError("Unexpected output type")

            if set(output.get("data", {})) - ALLOWED_MIME_TYPES:
                raise ValueError("Unexpected MIME representation")

            if output.get("execution_count") is not None:
                raise ValueError("Output execution count retained")

            if output.get("metadata"):
                raise ValueError("Output metadata retained")


def write_notebook(path, notebook):
    # Exclusive creation prevents accidental overwriting.
    with path.open("x", encoding="utf-8") as handle:
        json.dump(
            notebook,
            handle,
            indent=1,
            ensure_ascii=False,
        )
        handle.write("\n")

    path.chmod(0o600)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["research", "public"],
        required=True,
    )

    parser.add_argument(
        "--manifest",
        type=Path,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    os.umask(0o077)

    output_dir = args.output_dir.resolve()

    if (
        output_dir.is_relative_to(PROJECT_ROOT)
        or PROJECT_ROOT.is_relative_to(output_dir)
    ):
        parser.error(
            "Output directory must be separate from the repository."
        )

    if output_dir.exists():
        parser.error(
            "Output directory already exists. "
            "Choose a new directory."
        )

    if args.mode == "research" and args.manifest is None:
        parser.error("Research mode requires a retention manifest")

    if args.mode == "public" and args.manifest is not None:
        parser.error("Public mode does not use a retention manifest")

    paths = sorted(NOTEBOOK_DIR.glob("*.ipynb"))

    if not paths:
        raise RuntimeError("No source notebooks found")

    manifest = None

    if args.mode == "research":

        manifest = load_json(args.manifest)

        if manifest["schema_version"] != 1:
            raise ValueError("Unsupported manifest version")

        if manifest["publication_status"] != "private_research_only":
            raise ValueError("Unexpected manifest publication status")

        if set(manifest["notebooks"]) != {p.name for p in paths}:
            raise ValueError("Manifest notebook inventory mismatch")

    prepared = []

    total_before = 0
    total_after = 0
    total_mime_types = Counter()

    print(f"Mode: {args.mode}")
    print(f"Destination: {output_dir}\n")

    # Prepare and validate every notebook before writing any.
    for path in paths:

        original = load_json(path)

        if manifest is not None:
            entry = manifest["notebooks"][path.name]

            selections = verify_manifest_entry(
                original,
                entry,
                path.name,
            )
        else:
            selections = {}

        expected_outputs = sum(
            len(indices)
            for indices in selections.values()
        )

        cleaned = clean_notebook(
            original,
            selections,
        )

        validate_cleaned_notebook(
            original,
            cleaned,
            expected_outputs,
        )

        before = count_outputs(original)
        after = count_outputs(cleaned)
        mime_types = count_mime_types(cleaned)

        total_before += before
        total_after += after
        total_mime_types.update(mime_types)

        prepared.append((path.name, cleaned))

        print(
            f"{path.name:45s} "
            f"outputs={before:3d} -> {after:3d}  "
            f"figures={mime_types['image/png']:2d}"
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=False,
        mode=0o700,
    )

    for filename, notebook in prepared:
        write_notebook(
            output_dir / filename,
            notebook,
        )

    print("\nSummary")
    print(f"Notebooks written: {len(prepared)}")
    print(f"Original outputs: {total_before}")
    print(f"Retained outputs: {total_after}")
    print(f"Removed outputs: {total_before - total_after}")

    print("\nRetained MIME representations:")

    for mime_type, count in sorted(total_mime_types.items()):
        print(f"  {mime_type}: {count}")

    if not total_mime_types:
        print("  None")

    print("\nAll notebook sources preserved.")
    print("Original notebooks were not modified.")


if __name__ == "__main__":
    main()
"""
Validate internal Markdown links in the prospective repository source tree.

Checks relative file and directory links, image references and
conventional GitHub-style Markdown heading anchors.

External URLs are counted but not accessed.

This is a lightweight checker for RailPulse's documentation conventions,
rather than a complete Markdown parser.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit


PROJECT_ROOT = Path(__file__).resolve().parents[1]

LINK_PATTERN = re.compile(
    r"\]\(\s*(<[^>]+>|[^\s)]+)"
    r"(?:\s+\"[^\"]*\")?\s*\)"
)

HEADING_PATTERN = re.compile(
    r"^\s{0,3}#{1,6}\s+(.+?)\s*$"
)

FENCE_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})")


def repository_paths() -> set[Path]:
    """Return tracked and non-ignored untracked repository paths."""

    result = subprocess.check_output(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        cwd=PROJECT_ROOT,
    )

    return {
        (PROJECT_ROOT / path.decode()).resolve()
        for path in result.split(b"\0")
        if path
        and (PROJECT_ROOT / path.decode()).is_file()
    }


def markdown_lines(path: Path):
    """Yield Markdown lines outside fenced code blocks."""

    fence = None

    for number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        match = FENCE_PATTERN.match(line)

        if match:
            marker = match.group(1)

            if fence is None:
                fence = marker
            elif (
                marker[0] == fence[0]
                and len(marker) >= len(fence)
                and not line[match.end():].strip()
            ):
                fence = None

            continue

        if fence is None:
            yield number, line


def heading_slug(heading: str) -> str:
    """Construct an approximate GitHub-style heading anchor."""

    heading = re.sub(r"\s+#+\s*$", "", heading)
    heading = heading.strip().lower()
    heading = re.sub(r"[^\w\s-]", "", heading)

    return heading.replace(" ", "-")


def markdown_anchors(path: Path) -> set[str]:
    """Extract heading anchors, including repeated heading suffixes."""

    anchors = set()
    counts = Counter()

    for _, line in markdown_lines(path):
        match = HEADING_PATTERN.match(line)

        if not match:
            continue

        base = heading_slug(match.group(1))
        suffix = counts[base]

        anchor = base if suffix == 0 else f"{base}-{suffix}"

        while anchor in anchors:
            suffix += 1
            anchor = f"{base}-{suffix}"

        counts[base] = suffix + 1
        anchors.add(anchor)

    return anchors


def main() -> int:
    paths = repository_paths()

    documents = sorted(
        path for path in paths
        if path.suffix.lower() == ".md"
    )

    if not documents:
        print("ERROR: No Markdown documents found.")
        return 1

    internal_links = 0
    external_links = 0
    anchor_checks = 0
    findings = []
    anchor_cache = {}

    for document in documents:
        relative_document = document.relative_to(PROJECT_ROOT)

        print(f"Checking: {relative_document}")

        for number, line in markdown_lines(document):
            # Remove simple inline code spans.
            line = re.sub(r"`[^`]*`", "", line)

            for match in LINK_PATTERN.finditer(line):
                destination = match.group(1).strip("<>")
                parsed = urlsplit(destination)

                if parsed.scheme or parsed.netloc:
                    external_links += 1
                    continue

                internal_links += 1

                relative_path = unquote(parsed.path)

                if not relative_path:
                    target = document
                elif relative_path.startswith("/"):
                    target = (
                        PROJECT_ROOT / relative_path.lstrip("/")
                    ).resolve()
                else:
                    target = (
                        document.parent / relative_path
                    ).resolve()

                prefix = f"{relative_document}:{number}"

                if not target.is_relative_to(PROJECT_ROOT):
                    findings.append(
                        f"{prefix}: Link escapes repository: "
                        f"{destination}"
                    )
                    continue

                if target.is_dir():
                    included = any(
                        path.is_relative_to(target)
                        for path in paths
                    )
                else:
                    included = target in paths

                if not included:
                    findings.append(
                        f"{prefix}: Missing or excluded target: "
                        f"{destination}"
                    )
                    continue

                if (
                    parsed.fragment
                    and target.is_file()
                    and target.suffix.lower() == ".md"
                ):
                    anchor_checks += 1

                    if target not in anchor_cache:
                        anchor_cache[target] = markdown_anchors(
                            target
                        )

                    fragment = unquote(parsed.fragment)

                    if fragment not in anchor_cache[target]:
                        findings.append(
                            f"{prefix}: Missing heading anchor: "
                            f"{destination}"
                        )

    print()
    print("=" * 70)
    print("DOCUMENTATION LINK CHECK SUMMARY")
    print("=" * 70)
    print(f"Markdown documents: {len(documents)}")
    print(f"Internal links checked: {internal_links}")
    print(f"Heading anchors checked: {anchor_checks}")
    print(f"External links skipped: {external_links}")
    print(f"Findings: {len(findings)}")

    if findings:
        print()

        for finding in findings:
            print(f"ERROR: {finding}")

        return 1

    print("All internal documentation link checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

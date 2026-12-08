"""Local publication safeguards for Git commits and pushes."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDITOR = ROOT / "scripts" / "audit_publication.py"

OID_PATTERN = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def run(command):
    subprocess.run(
        command,
        cwd=ROOT,
        check=True,
    )


def git(*args):
    return subprocess.check_output(
        ["git", *args],
        cwd=ROOT,
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()


def audit(*args):
    run([sys.executable, str(AUDITOR), *args])


def scan_secrets(*args):
    executable = shutil.which("gitleaks")

    if executable is None:
        raise RuntimeError("Gitleaks is required.")

    run([
        executable,
        "git",
        ".",
        *args,
        "--redact=100",
        "--ignore-gitleaks-allow",
        "--no-banner",
        "--no-color",
    ])


def pre_commit():
    print("Publication safeguards: pre-commit", flush=True)

    audit("--staged")

    scan_secrets("--pre-commit", "--staged")

    print("Pre-commit publication checks passed.")


def outgoing_commits(lines):
    commits = set()

    for line in lines:
        fields = line.split()

        if len(fields) != 4:
            raise RuntimeError("Invalid outgoing reference record.")

        local_ref, local_oid, remote_ref, remote_oid = fields

        if not all(
            OID_PATTERN.fullmatch(oid)
            for oid in (local_oid, remote_oid)
        ):
            raise RuntimeError("Invalid outgoing object identifier.")

        if not remote_ref.startswith(
            ("refs/heads/", "refs/tags/")
        ):
            raise RuntimeError("Unsupported remote reference type.")

        if set(local_oid) == {"0"}:
            # Deletion introduces no new Git objects.
            continue

        object_type = git("cat-file", "-t", local_oid)

        if object_type != "commit":
            raise RuntimeError(
                "Only commit objects may be published. "
                "Annotated tags are not currently supported."
            )

        commits.add(local_oid)

    return sorted(commits)


def pre_push():
    print("Publication safeguards: pre-push", flush=True)

    if git("rev-parse", "--is-shallow-repository") != "false":
        raise RuntimeError(
            "Complete Git history is required before pushing."
        )

    commits = outgoing_commits(sys.stdin)

    if not commits:
        print("No outgoing commit objects to audit.")
        return

    audit("--history-from", *commits)

    scan_secrets(
        "--log-opts=" + " ".join(commits)
    )

    print("Pre-push publication checks passed.")


def main():
    # Inspect original Git objects, not replacement objects.
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"

    try:
        if len(sys.argv) != 2:
            raise RuntimeError("Expected one hook mode.")

        mode = sys.argv[1]

        if mode == "pre-commit":
            pre_commit()
        elif mode == "pre-push":
            pre_push()
        else:
            raise RuntimeError("Unknown hook mode.")

        return 0

    except subprocess.CalledProcessError:
        print(
            "Publication blocked: validation command failed.",
            file=sys.stderr,
        )
        return 1

    except (RuntimeError, OSError, ValueError) as exc:
        print(
            f"Publication blocked: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())

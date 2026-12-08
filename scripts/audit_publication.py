"""Audit Git blobs, never unstaged working-tree content."""
import argparse
import json
import subprocess
from pathlib import PurePosixPath
from publication_notebook_checks import validate_notebook

WARNING_SIZE = 256 * 1024
MAX_SIZE = 1024 * 1024
ALLOWED_EXACT = {
    '.env.example', '.gitignore', 'frontend/.gitignore', 'LICENSE', 'NOTICE',
    'analytics/seeds/corridor_reference.csv', 'frontend/package.json',
    'frontend/package-lock.json', 'frontend/tsconfig.json',
    'frontend/tsconfig.app.json', 'frontend/tsconfig.node.json',
    'frontend/public/railpulse.svg', '.githooks/pre-commit', '.githooks/pre-push',
}
ALLOWED_SUFFIXES = {'.py', '.sql', '.yml', '.yaml', '.md', '.ipynb', '.js', '.ts', '.tsx', '.css', '.html', '.txt', '.sh', '.toml'}
BLOCKED_COMPONENTS = {'node_modules', '__pycache__', '.ipynb_checkpoints', '.pytest_cache', '.git', '.venv', 'venv'}
BLOCKED_PREFIXES = ('data/', 'models/', 'logs/', 'rpvenv/', '.dbtvenv/', 'analytics/target/', 'analytics/logs/', 'analytics/dbt_packages/', 'frontend/dist/')


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', *args], stderr=subprocess.PIPE)


def validate_path(path):
    lower = path.lower()
    parts = lower.split('/')
    if any(p in BLOCKED_COMPONENTS or p in {'', '.', '..'} for p in parts) or lower.startswith(BLOCKED_PREFIXES):
        return 'Prohibited directory or invalid path'
    if any(p.startswith('.env') for p in parts) and path != '.env.example':
        return 'Local environment configuration prohibited'
    if path not in ALLOWED_EXACT and PurePosixPath(path).suffix.lower() not in ALLOWED_SUFFIXES:
        return 'File type or path not explicitly permitted'
    return None


def index_entries():
    for entry in git('ls-files', '--stage', '-z').split(b'\0'):
        if entry:
            metadata, path = entry.split(b'\t', 1)
            mode, oid, stage = metadata.decode('ascii').split()
            if stage != '0':
                raise ValueError('Unmerged index entry')
            yield path.decode('utf-8'), mode, oid


def tree_entries(commit):
    for entry in git('ls-tree', '-r', '-z', commit).split(b'\0'):
        if entry:
            metadata, path = entry.split(b'\t', 1)
            mode, kind, oid = metadata.decode('ascii').split()
            yield path.decode('utf-8'), mode, oid


def validate_blob(path, oid):
    size = int(git('cat-file', '-s', oid))
    if size > MAX_SIZE:
        return [('ERROR', f'File exceeds {MAX_SIZE} bytes')]
    findings = []
    if size > WARNING_SIZE:
        findings.append(('WARNING', f'File exceeds {WARNING_SIZE} bytes'))
    try:
        text = git('cat-file', 'blob', oid).decode('utf-8')
    except UnicodeDecodeError:
        return findings + [('ERROR', 'Invalid UTF-8 content')]
    if any(ord(c) < 32 and c not in '\t\n\r' for c in text) or '\x7f' in text:
        return findings + [('ERROR', 'Binary or unexpected control characters')]
    if path.lower().endswith('.ipynb'):
        try:
            findings.extend(validate_notebook(json.loads(text)))
        except (ValueError, TypeError, RecursionError):
            findings.append(('ERROR', 'Invalid notebook JSON or structure'))
    return findings


def audit_entries(entries, seen, label):
    errors = warnings = 0
    for path, mode, oid in entries:
        key = (path, mode, oid)
        if key in seen:
            continue
        seen.add(key)
        reason = validate_path(path)
        if reason:
            findings = [('ERROR', reason)]
        elif mode not in {'100644', '100755'}:
            findings = [('ERROR', 'Prohibited Git file mode')]
        else:
            findings = validate_blob(path, oid)
        for severity, message in findings:
            print(f'{severity}: {label}: {path!r}: {message}')
            errors += severity == 'ERROR'
            warnings += severity == 'WARNING'
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--staged', action='store_true')
    modes.add_argument('--commit')
    modes.add_argument('--history', action='store_true')
    modes.add_argument('--history-from', nargs='+', metavar='REF')
    args = parser.parse_args()
    seen = set()
    errors = warnings = 0
    try:
        if args.staged:
            errors, warnings = audit_entries(index_entries(), seen, 'index')
        else:
            if args.history or args.history_from:
                if git('rev-parse', '--is-shallow-repository').strip() != b'false':
                    raise ValueError('Shallow history')
                if args.history_from:
                    roots = [
                        git(
                            'rev-parse', '--verify',
                            '--end-of-options', ref + '^{commit}'
                        ).decode('ascii').strip()
                        for ref in args.history_from
                    ]
                    commits = git(
                        'rev-list', *roots
                    ).decode('ascii').splitlines()
                else:
                    commits = git(
                        'rev-list', '--all', 'HEAD'
                    ).decode('ascii').splitlines()
            else:
                commits = [git('rev-parse', '--verify', '--end-of-options', args.commit + '^{commit}').decode('ascii').strip()]
            if not commits:
                raise ValueError('No commits')
            for commit in commits:
                e, w = audit_entries(tree_entries(commit), seen, commit[:12])
                errors += e
                warnings += w
    except (OSError, subprocess.CalledProcessError, ValueError, RecursionError):
        print('ERROR: Audit could not complete; Git or input validation failed.')
        return 1
    print(f'Unique entries: {len(seen)}; errors: {errors}; warnings: {warnings}')
    return int(errors > 0)


if __name__ == '__main__':
    raise SystemExit(main())

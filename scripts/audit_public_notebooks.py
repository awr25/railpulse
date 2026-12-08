"""Validate public notebooks without printing notebook contents."""
import argparse
import json
from pathlib import Path
import nbformat
from publication_notebook_checks import validate_notebook


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--notebook-dir', type=Path, required=True)
    args = parser.parse_args()
    paths = sorted(args.notebook_dir.rglob('*.ipynb'))
    if not paths:
        print('ERROR: No notebooks found')
        return 1
    errors = warnings = 0
    for path in paths:
        try:
            notebook = json.loads(path.read_text(encoding='utf-8'))
            nbformat.validate(nbformat.from_dict(notebook))
            findings = validate_notebook(notebook)
        except Exception:
            findings = [('ERROR', 'Notebook read or schema validation failed')]
        for severity, message in findings:
            print(f'{severity}: {str(path)!r}: {message}')
            errors += severity == 'ERROR'
            warnings += severity == 'WARNING'
    print(f'Notebooks: {len(paths)}; errors: {errors}; warnings: {warnings}')
    return int(errors > 0)


if __name__ == '__main__':
    raise SystemExit(main())

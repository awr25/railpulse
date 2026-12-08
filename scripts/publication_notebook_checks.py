"""Shared, content-redacted notebook publication checks."""
import re
import json

PATTERNS = {
    'railway_rid': r'\b20\d{13}\b',
    'absolute_local_path': r'/(?:home|Users|mnt|media|root|tmp)/|[A-Za-z]:\\Users\\',
    'credential_literal': r'''(?:api[_-]?key|password|secret|token|authorization)\s*[:=]\s*["'][^"'\n]+["']''',
    'attachment_reference': r'attachment:',
    'possible_empirical_comment': r'''(?:#|^\s*['"]{3}).*(?:\b\d+\.\d+\b|\d+(?:\.\d+)?%)''',
}
PATTERNS = {k: re.compile(v, re.I) for k, v in PATTERNS.items()}


def validate_notebook(notebook):
    """Return (severity, message) pairs without source excerpts."""
    findings = []
    def error(message):
        findings.append(('ERROR', message))
    def scan(text, location):
        for number, line in enumerate(text.splitlines(), 1):
            for category, pattern in PATTERNS.items():
                if pattern.search(line):
                    severity = 'WARNING' if category == 'possible_empirical_comment' else 'ERROR'
                    findings.append((severity, f'{category}: {location}, line {number}'))
    def metadata(value, allowed, location):
        if not isinstance(value, dict):
            error(f'{location}: invalid metadata')
            return
        if set(value) - allowed:
            error(f'{location}: unexpected metadata')
        scan(json.dumps(value, indent=2), location)
    if not isinstance(notebook, dict) or notebook.get('nbformat') != 4 or not isinstance(notebook.get('cells'), list):
        return [('ERROR', 'Invalid version 4 notebook structure')]
    metadata(notebook.get('metadata'), {'kernelspec', 'language_info'}, 'notebook metadata')
    for index, cell in enumerate(notebook['cells']):
        location = f'cell {index}'
        if not isinstance(cell, dict) or cell.get('cell_type') not in {'code', 'markdown', 'raw'}:
            error(f'{location}: invalid cell structure')
            continue
        if cell.get('outputs') or (cell['cell_type'] == 'code' and cell.get('outputs') != []):
            error(f'{location}: saved or invalid outputs')
        if 'attachments' in cell:
            error(f'{location}: attachments prohibited')
        if cell.get('execution_count') is not None:
            error(f'{location}: execution count not null')
        metadata(cell.get('metadata'), {'tags'}, location + ' metadata')
        source = cell.get('source')
        if isinstance(source, list) and all(isinstance(s, str) for s in source):
            source = ''.join(source)
        if not isinstance(source, str):
            error(f'{location}: invalid source')
        else:
            scan(source, location)
    return findings

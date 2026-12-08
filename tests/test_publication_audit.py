"""Exercise publication policy against isolated real Git repositories."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

AUDITOR = Path(__file__).resolve().parents[1] / 'scripts/audit_publication.py'

@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith('GIT_'):
            monkeypatch.delenv(key)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'config', 'user.name', 'Synthetic Test')
    git(tmp_path, 'config', 'user.email', 'test@example.invalid')
    git(tmp_path, 'config', 'core.hooksPath', '/dev/null')
    return tmp_path


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True)


def stage(repo, name, content=b'example\n'):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    git(repo, 'add', '--', name)
    return path


def audit(repo, *args, expected=0, contains=None):
    result = subprocess.run([sys.executable, str(AUDITOR), *args], cwd=repo,
                            capture_output=True, text=True)
    assert result.returncode == expected, result.stdout + result.stderr
    if contains:
        assert contains in result.stdout
    return result.stdout


@pytest.mark.parametrize('name', ['src/example.py', 'analytics/models/example.sql',
    'src/railpulse/models/example.py', 'analytics/seeds/corridor_reference.csv',
    'frontend/package.json', '.env.example', '.githooks/pre-push'])
def test_allowed(repo, name):
    stage(repo, name)
    audit(repo, '--staged', contains='errors: 0; warnings: 0')


@pytest.mark.parametrize('name', ['unexpected.csv', 'unexpected.json', 'sample.parquet',
    'model.joblib', 'data/example.py', 'models/example.py', '.env', 'frontend/.env.local',
    'frontend/node_modules/example.js', 'analytics/target/example.sql', 'logs/example.txt',
    'sample.sqlite', 'sample.png', 'sample.zip'])
def test_prohibited(repo, name):
    stage(repo, name)
    audit(repo, '--staged', expected=1, contains='ERROR:')


@pytest.mark.parametrize('content', [b'\xff', b'abc\x00def'])
def test_binary(repo, content):
    stage(repo, 'example.py', content)
    audit(repo, '--staged', expected=1)


def test_symlink(repo):
    (repo / 'link.py').symlink_to('target.py')
    git(repo, 'add', 'link.py')
    audit(repo, '--staged', expected=1, contains='Prohibited Git file mode')


@pytest.mark.parametrize('size,expected,warnings', [(256*1024,0,0), (256*1024+1,0,1),
    (1024*1024,0,1), (1024*1024+1,1,0)])
def test_size(repo, size, expected, warnings):
    stage(repo, 'example.txt', b'a'*size)
    audit(repo, '--staged', expected=expected, contains=f'errors: {expected}; warnings: {warnings}')


def notebook(**changes):
    cell = dict(cell_type='code', metadata={}, source='x = 1', outputs=[], execution_count=None)
    cell.update(changes)
    return json.dumps(dict(nbformat=4, nbformat_minor=4, metadata={}, cells=[cell])).encode()


def test_clean_notebook(repo):
    stage(repo, 'example.ipynb', notebook())
    audit(repo, '--staged')


@pytest.mark.parametrize('changes', [dict(outputs=[{}]), dict(execution_count=1),
    dict(attachments={}), dict(metadata={'unexpected': True}),
    dict(source='202601010000001'), dict(source='/home/example/file'),
    dict(source='password = "synthetic-placeholder"'), dict(source='attachment:example'),
    dict(source=123)])
def test_notebook_errors(repo, changes):
    stage(repo, 'example.ipynb', notebook(**changes))
    output = audit(repo, '--staged', expected=1)
    assert 'synthetic-placeholder' not in output
    assert '202601010000001' not in output


def test_notebook_warning(repo):
    stage(repo, 'example.ipynb', notebook(source='# Example 12.5%'))
    audit(repo, '--staged', contains='errors: 0; warnings: 1')


def test_invalid_json(repo):
    stage(repo, 'example.ipynb', b'{')
    audit(repo, '--staged', expected=1)


def test_unsafe_index_clean_worktree(repo):
    path = stage(repo, 'example.ipynb', notebook(execution_count=1))
    path.write_bytes(notebook())
    audit(repo, '--staged', expected=1)


def test_safe_index_unsafe_worktree(repo):
    path = stage(repo, 'example.ipynb', notebook())
    path.write_bytes(notebook(execution_count=1))
    audit(repo, '--staged')


def test_deleted_file_in_history(repo):
    stage(repo, 'example.py')
    stage(repo, 'data/example.csv')
    git(repo, 'commit', '-qm', 'Synthetic prohibited file')
    git(repo, 'rm', 'data/example.csv')
    git(repo, 'commit', '-qm', 'Remove synthetic file')
    audit(repo, '--commit', 'HEAD')
    audit(repo, '--history', expected=1, contains='data/example.csv')


def test_git_failure(repo):
    audit(repo, '--commit', 'nonexistent-ref', expected=1, contains='Audit could not complete')

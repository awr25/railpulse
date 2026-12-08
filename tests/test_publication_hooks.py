"""Exercise real Git hooks against isolated local repositories."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

SOURCE = Path(__file__).resolve().parents[1]
ZERO = '0' * 40


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / 'work'
    root.mkdir()
    home = tmp_path / 'home'
    home.mkdir()
    for key in list(os.environ):
        if key.startswith('GIT_'):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_AUTHOR_NAME', 'Synthetic Test')
    monkeypatch.setenv('GIT_AUTHOR_EMAIL', 'test@example.invalid')
    monkeypatch.setenv('GIT_COMMITTER_NAME', 'Synthetic Test')
    monkeypatch.setenv('GIT_COMMITTER_EMAIL', 'test@example.invalid')
    tools = tmp_path / 'bin'
    tools.mkdir()
    for name, target in [('git', shutil.which('git')), ('python3', sys.executable)]:
        (tools / name).symlink_to(target)
    scanner = tools / 'gitleaks'
    scanner.write_text('#!/bin/sh\nexit "${TEST_SCANNER_EXIT:-0}"\n')
    scanner.chmod(0o755)
    monkeypatch.setenv('PATH', str(tools))
    monkeypatch.setenv('TEST_SCANNER_EXIT', '0')
    def git(*args, ok=True):
        result = subprocess.run(['git', *args], cwd=root, text=True, capture_output=True)
        if ok:
            assert result.returncode == 0, result.stdout + result.stderr
        return result
    git('init', '-b', 'main', '--object-format=sha1')
    git('config', 'core.hooksPath', '.githooks')
    git('config', 'commit.gpgsign', 'false')
    for directory, names in [('scripts', ['publication_hooks.py', 'audit_publication.py', 'publication_notebook_checks.py']), ('.githooks', ['pre-commit', 'pre-push'])]:
        (root / directory).mkdir()
        for name in names:
            shutil.copy2(SOURCE / directory / name, root / directory / name)
    (root / 'example.py').write_text('x = 1\n')
    git('add', '.')
    git('commit', '-m', 'Initial synthetic source')
    remote = tmp_path / 'remote.git'
    git('init', '--bare', str(remote))
    git('remote', 'add', 'origin', str(remote))
    return root, git, scanner


def hook(repo, record):
    root, _, _ = repo
    return subprocess.run([str(root / '.githooks/pre-push'), 'origin', 'unused'], cwd=root, input=record, text=True, capture_output=True)


def test_clean_push(repo):
    _, git, _ = repo
    git('push', 'origin', 'main')


def test_prohibited_commit(repo):
    root, git, _ = repo
    before = git('rev-parse', 'HEAD').stdout
    (root / 'sample.parquet').write_text('synthetic')
    git('add', 'sample.parquet')
    result = git('commit', '-m', 'Unsafe fixture', ok=False)
    assert result.returncode != 0
    assert 'Publication blocked' in result.stdout + result.stderr
    assert git('rev-parse', 'HEAD').stdout == before


@pytest.mark.parametrize('status', ['1', '2'])
def test_scanner_failure(repo, monkeypatch, status):
    root, git, _ = repo
    (root / 'example.py').write_text('x = 2\n')
    git('add', 'example.py')
    monkeypatch.setenv('TEST_SCANNER_EXIT', status)
    assert git('commit', '-m', 'Scanner failure', ok=False).returncode != 0
    assert git('push', 'origin', 'main', ok=False).returncode != 0


def test_missing_scanner(repo):
    root, git, scanner = repo
    scanner.unlink()
    (root / 'example.py').write_text('x = 2\n')
    git('add', 'example.py')
    assert git('commit', '-m', 'Missing scanner', ok=False).returncode != 0
    assert git('push', 'origin', 'main', ok=False).returncode != 0


def test_unsafe_history(repo):
    root, git, _ = repo
    (root / 'sample.parquet').write_text('synthetic')
    git('add', 'sample.parquet')
    git('-c', 'core.hooksPath=/dev/null', 'commit', '-m', 'Unsafe fixture')
    git('rm', 'sample.parquet')
    git('commit', '-m', 'Remove fixture')
    assert git('push', 'origin', 'main', ok=False).returncode != 0
    assert not git('ls-remote', 'origin').stdout


def test_tags(repo):
    _, git, _ = repo
    git('tag', 'lightweight')
    git('push', 'origin', 'refs/tags/lightweight')
    git('tag', '-a', 'annotated', '-m', 'Synthetic annotation')
    assert git('push', 'origin', 'refs/tags/annotated', ok=False).returncode != 0


def test_multiple_refs(repo):
    root, git, _ = repo
    git('switch', '-c', 'unsafe')
    (root / 'sample.parquet').write_text('synthetic')
    git('add', 'sample.parquet')
    git('-c', 'core.hooksPath=/dev/null', 'commit', '-m', 'Unsafe fixture')
    assert git('push', 'origin', 'main', 'unsafe', ok=False).returncode != 0
    assert not git('ls-remote', 'origin').stdout


def test_unreferenced_commit(repo):
    root, git, _ = repo
    git('switch', '--detach')
    (root / 'sample.parquet').write_text('synthetic')
    git('add', 'sample.parquet')
    git('-c', 'core.hooksPath=/dev/null', 'commit', '-m', 'Unsafe fixture')
    oid = git('rev-parse', 'HEAD').stdout.strip()
    git('switch', 'main')
    assert git('push', 'origin', f'{oid}:refs/heads/unsafe', ok=False).returncode != 0


def test_shallow(repo):
    root, git, _ = repo
    oid = git('rev-parse', 'HEAD').stdout.strip()
    (root / '.git/shallow').write_text(oid + '\n')
    assert hook(repo, f'HEAD {oid} refs/heads/main {ZERO}\n').returncode != 0


def test_reference_records(repo):
    _, git, _ = repo
    oid = git('rev-parse', 'HEAD').stdout.strip()
    assert hook(repo, 'invalid record\n').returncode != 0
    assert hook(repo, f'HEAD {oid} refs/agents/test {ZERO}\n').returncode != 0
    assert hook(repo, f'(delete) {ZERO} refs/heads/main {oid}\n').returncode == 0

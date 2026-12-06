import re
from pathlib import Path

import pytest

from server import __version__
from server.version import bumped, is_newer, parse, sort_key, windows_tuple


def test_current_version_is_valid_semver():
    parse(__version__)


@pytest.mark.parametrize('older,newer', [
    ('1.0.0', '1.0.1'), ('1.0.9', '1.1.0'), ('1.9.9', '2.0.0'), ('1.0.0', '1.0.10'),
    ('1.3.0-beta.1', '1.3.0'), ('1.3.0-beta.1', '1.3.0-beta.2'), ('1.3.0-beta.2', '1.3.0-beta.10'),
    ('1.3.0-alpha', '1.3.0-beta'), ('1.3.0-beta', '1.3.0-beta.1'), ('1.3.0-rc.1', '1.3.0'),
])
def test_ordering_follows_semver(older, newer):
    assert is_newer(newer, older) and not is_newer(older, newer)
    assert sorted([newer, older], key=sort_key) == [older, newer]


def test_same_version_is_not_newer_and_tags_are_accepted():
    assert not is_newer('1.2.3', '1.2.3')
    assert not is_newer('v1.2.3', '1.2.3')
    assert parse('v1.2.3-rc.1') == (1, 2, 3, 'rc.1')


@pytest.mark.parametrize('text', ['1.0', '1.0.0.0', 'one.two.three', '1.0.0-', '', '1.0.0+build'])
def test_invalid_versions_are_rejected(text):
    with pytest.raises(ValueError):
        parse(text)


@pytest.mark.parametrize('current,part,expected', [
    ('1.0.0', 'patch', '1.0.1'), ('1.0.1', 'minor', '1.1.0'), ('1.1.0', 'major', '2.0.0'),
    ('1.3.0-beta.2', 'patch', '1.3.0'),  # finishing a pre-release
    ('1.2.0', '1.3.0-beta.1', '1.3.0-beta.1'), ('1.2.0', 'v1.2.1', '1.2.1'),
])
def test_bumping(current, part, expected):
    assert bumped(current, part) == expected


@pytest.mark.parametrize('part', ['1.0.0', '0.9.0', 'huge'])
def test_bump_refuses_going_backwards_or_nonsense(part):
    with pytest.raises(ValueError):
        bumped('1.0.0', part)


def test_windows_file_version_drops_prerelease_label():
    assert windows_tuple('1.3.0-beta.1') == (1, 3, 0, 0)


def test_bump_tool_rewrites_only_the_version_line(tmp_path, monkeypatch):
    import tools.bump as bump
    init = tmp_path / '__init__.py'
    init.write_text('"""Docstring."""\n__version__ = \'1.4.2\'\n', encoding='utf-8')
    monkeypatch.setattr(bump, 'INIT', init)
    assert bump.main(['minor']) == 0
    assert init.read_text(encoding='utf-8') == '"""Docstring."""\n__version__ = \'1.5.0\'\n'
    assert bump.main(['1.0.0']) == 1  # backwards: refused, file untouched
    assert re.search(r"'1\.5\.0'", init.read_text(encoding='utf-8'))


def test_version_resource_matches_package_version(tmp_path):
    import subprocess, sys
    out = tmp_path / 'version_info.txt'
    subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'tools' / 'version_info.py'), str(out)], check=True)
    text = out.read_text(encoding='utf-8')
    assert f"StringStruct('ProductVersion', '{__version__}')" in text
    assert f'filevers={windows_tuple(__version__)}' in text

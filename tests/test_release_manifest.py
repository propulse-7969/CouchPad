import hashlib
import json

import pytest

from server import __version__
from server.version import MIN_SUPPORTED, parse, sort_key
from tools.release_manifest import main, manifest


@pytest.fixture
def installer(tmp_path):
    path = tmp_path / 'CouchPadSetup.exe'
    path.write_bytes(b'MZ fake installer bytes')
    return path


def test_manifest_points_at_the_versioned_release_asset(installer):
    data = manifest('1.3.0', 'owner/CouchPad', installer, '2026-12-20')
    assert data['version'] == '1.3.0' and data['prerelease'] is False
    assert data['installer'] == {
        'name': 'CouchPadSetup.exe',
        'url': 'https://github.com/owner/CouchPad/releases/download/v1.3.0/CouchPadSetup.exe',
        'sha256': hashlib.sha256(b'MZ fake installer bytes').hexdigest(),
        'size': len(b'MZ fake installer bytes'),
    }
    assert data['notes'] == 'https://github.com/owner/CouchPad/releases/tag/v1.3.0'


def test_prerelease_is_flagged(installer):
    assert manifest('1.3.0-beta.1', 'o/r', installer, '2026-12-20')['prerelease'] is True


def test_min_supported_cannot_be_newer_than_the_release(installer):
    with pytest.raises(ValueError):
        manifest('1.0.0', 'o/r', installer, '2026-12-20', min_supported='1.1.0')


def test_min_supported_is_valid_and_not_ahead_of_this_version():
    parse(MIN_SUPPORTED)
    assert sort_key(MIN_SUPPORTED) <= sort_key(__version__)


def test_cli_writes_latest_json_and_checksum(installer):
    assert main(['--installer', str(installer), '--repo', 'owner/CouchPad', '--released', '2026-12-20']) == 0
    data = json.loads((installer.parent / 'latest.json').read_text(encoding='utf-8'))
    assert data['version'] == __version__ and data['released'] == '2026-12-20'
    checksum = (installer.parent / 'CouchPadSetup.exe.sha256').read_text(encoding='utf-8')
    assert checksum == f"{data['installer']['sha256']}  CouchPadSetup.exe\n"


def test_cli_refuses_a_missing_installer(tmp_path):
    assert main(['--installer', str(tmp_path / 'missing.exe')]) == 1

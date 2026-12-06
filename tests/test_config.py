import json
import logging

import pytest

from server.config import Settings, SettingsError


def write(tmp_path, data):
    path = tmp_path / 'config.json'
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
    return path


def test_missing_file_means_defaults(tmp_path):
    assert Settings.load(tmp_path / 'config.json') == Settings()


def test_known_settings_are_applied(tmp_path):
    settings = Settings.load(write(tmp_path, {'port': 9000, 'auto_update': False}))
    assert settings.port == 9000 and settings.auto_update is False


def test_settings_from_another_version_are_ignored_not_fatal(tmp_path, caplog):
    """A config.json written by a newer (or older) CouchPad must not stop this one from starting."""
    with caplog.at_level(logging.WARNING):
        settings = Settings.load(write(tmp_path, {'port': 9000, 'future_feature': True, 'update_channel': 'beta'}))
    assert settings.port == 9000
    assert 'future_feature' in caplog.text and 'update_channel' in caplog.text


def test_notepad_byte_order_mark_is_accepted(tmp_path):
    path = tmp_path / 'config.json'
    path.write_bytes(b'\xef\xbb\xbf{"port": 9001}')
    assert Settings.load(path).port == 9001


@pytest.mark.parametrize('content,hint', [
    ('{"port": 9000,', "isn't valid JSON"),
    ('[1, 2]', 'JSON object'),
    ({'port': 99999}, 'port'),
    ({'update_url': 'ftp://x'}, 'update_url'),
])
def test_unusable_settings_explain_how_to_fix_them(tmp_path, content, hint):
    with pytest.raises(SettingsError) as error:
        Settings.load(write(tmp_path, content))
    assert hint in str(error.value) and 'delete' in str(error.value)

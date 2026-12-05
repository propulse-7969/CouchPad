import json
from unittest.mock import Mock

import pytest
from server.protocol import decode
from server.media import MediaController
from server.session import Session
from server.gamepad.mock_backend import MockBackend


@pytest.mark.parametrize('text', ['Hello laptop!', 'caf\u00e9 \u4f60\u597d \U0001f600'])
def test_text_reaches_keyboard_through_session(text):
    media = MediaController(True)
    media.mock = False
    media.keyboard = Mock()
    backend = MockBackend()
    Session(backend, media).handle(decode(json.dumps(dict(t='text', text=text))))
    media.keyboard.type.assert_called_once_with(text)
    assert not backend.state.buttons


@pytest.mark.parametrize('key', ['enter','backspace','tab','escape','space','left','right','up','down'])
def test_special_keys_are_tapped(key):
    media = MediaController(True)
    media.mock = False
    media.keyboard = Mock()
    media.text_keys = {key: object()}
    Session(MockBackend(), media).handle(decode(json.dumps(dict(t='key', key=key))))
    media.keyboard.tap.assert_called_once_with(media.text_keys[key])


@pytest.mark.parametrize('data', [
    dict(t='text', text=''), dict(t='text', text='a'*513),
    dict(t='text', text='hello\nworld'), dict(t='text', text='\x00'),
    dict(t='key', key='ctrl'), dict(t='key', key='enter', d=1),
])
def test_invalid_keyboard_messages(data):
    with pytest.raises(ValueError):
        decode(json.dumps(data))


def test_mock_keyboard_never_injects_input():
    media = MediaController(True)
    media.keyboard = Mock()
    media.execute(dict(t='text', text='Preview'))
    media.execute(dict(t='key', key='enter'))
    media.keyboard.type.assert_not_called()
    media.keyboard.tap.assert_not_called()


def test_installed_app_allows_both_orientations():
    from pathlib import Path
    manifest = json.loads((Path(__file__).resolve().parents[1] / 'static/manifest.webmanifest').read_text())
    assert manifest['orientation'] == 'any'

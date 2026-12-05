import json
from unittest.mock import Mock

import pytest

from server.media import MediaController
from server.protocol import decode


def test_media_volume_rate_limited():
    media = MediaController(True)
    media.mock = False
    media.keyboard = Mock()
    media.keys = {'vol_up': object()}
    media.execute(decode(json.dumps(dict(t='media', a='vol_up'))).model_dump())
    media.keyboard.tap.assert_called_once()
    # Second call within 90ms should be ignored
    media.keyboard.reset_mock()
    media.execute(decode(json.dumps(dict(t='media', a='vol_up'))).model_dump())
    media.keyboard.tap.assert_not_called()


@pytest.mark.parametrize('action', ['seek_back', 'seek_forward'])
def test_seek_dispatches_allowlisted_arrow_key(action):
    media = MediaController(True)
    media.mock = False
    media.keyboard = Mock()
    media.keys = {action: object()}
    media.execute(decode(json.dumps(dict(t='media', a=action))).model_dump())
    media.keyboard.tap.assert_called_once_with(media.keys[action])


def test_text_input_sent_via_pynput():
    media = MediaController(True)
    media.mock = False
    media.keyboard = Mock()
    media.execute(decode(json.dumps(dict(t='text', text='hello'))).model_dump())
    media.keyboard.type.assert_called_once_with('hello')


def test_key_input_sent_via_pynput():
    media = MediaController(True)
    media.mock = False
    media.keyboard = Mock()
    media.text_keys = {'enter': object()}
    media.execute(decode(json.dumps(dict(t='key', key='enter'))).model_dump())
    media.keyboard.tap.assert_called_once_with(media.text_keys['enter'])


def test_mouse_move_accumulates_subpixel_remainder():
    media = MediaController(True, sensitivity=1, acceleration=0)
    media.mock = False
    media.mouse = Mock()
    media.execute(decode(json.dumps(dict(t='mouse', dx=0.6, dy=0.4))).model_dump())
    media.mouse.move.assert_called_once_with(0, 0)
    media.mouse.reset_mock()
    media.execute(decode(json.dumps(dict(t='mouse', dx=0.6, dy=0.4))).model_dump())
    media.mouse.move.assert_called_once_with(1, 0)


def test_click_press_and_release():
    media = MediaController(True)
    media.mock = False
    media.mouse = Mock()
    media.buttons = {'left': object()}
    media.execute(decode(json.dumps(dict(t='click', b='left', d=1))).model_dump())
    media.mouse.press.assert_called_once_with(media.buttons['left'])
    assert 'left' in media.held
    media.execute(decode(json.dumps(dict(t='click', b='left', d=0))).model_dump())
    media.mouse.release.assert_called_once_with(media.buttons['left'])
    assert 'left' not in media.held


def test_scroll():
    media = MediaController(True)
    media.mock = False
    media.mouse = Mock()
    media.execute(decode(json.dumps(dict(t='scroll', dy=3))).model_dump())
    media.mouse.scroll.assert_called_once_with(0, 3)


def test_reset_releases_held_mouse_buttons():
    media = MediaController(True)
    media.mock = False
    media.mouse = Mock()
    media.buttons = {'left': object(), 'right': object()}
    media.held = {'left', 'right'}
    media.reset()
    assert media.mouse.release.call_count == 2
    assert not media.held

def real_media():
    media = MediaController(True)
    media.mock = False
    media.keyboard, media.mouse = Mock(), Mock()
    media.ctrl = 'ctrl'
    return media


def test_horizontal_and_fractional_scroll():
    media = real_media()
    media.execute(decode(json.dumps(dict(t='scroll', dx=-0.25, dy=0.5))).model_dump())
    media.mouse.scroll.assert_called_once_with(-0.25, 0.5)


def test_pinch_zoom_holds_ctrl_and_always_releases_it():
    media = real_media()
    media.execute(decode(json.dumps(dict(t='zoom', steps=2))).model_dump())
    media.mouse.scroll.assert_called_once_with(0, 2)
    media.keyboard.press.assert_called_once_with('ctrl')
    media.keyboard.release.assert_called_once_with('ctrl')
    media.mouse.scroll.side_effect = OSError('blocked')
    with pytest.raises(OSError):
        media.execute(dict(t='zoom', steps=-1))
    assert media.keyboard.release.call_count == 2


def test_gesture_presses_combo_and_releases_in_reverse():
    media = real_media()
    media.gestures = {'desktop_next': ('ctrl', 'cmd', 'right')}
    media.execute(decode(json.dumps(dict(t='gesture', g='desktop_next'))).model_dump())
    assert [c.args[0] for c in media.keyboard.press.call_args_list] == ['ctrl', 'cmd', 'right']
    assert [c.args[0] for c in media.keyboard.release.call_args_list] == ['right', 'cmd', 'ctrl']


def test_gesture_releases_pressed_modifiers_when_a_key_fails():
    media = real_media()
    media.keyboard.press.side_effect = [None, OSError('blocked')]
    with pytest.raises(OSError):
        media.combo(('alt', 'tab'))
    media.keyboard.release.assert_called_once_with('alt')


def test_middle_click():
    media = real_media()
    media.buttons = {'middle': object()}
    media.execute(decode(json.dumps(dict(t='click', b='middle', d=1))).model_dump())
    media.mouse.press.assert_called_once_with(media.buttons['middle'])


@pytest.mark.parametrize('data', [
    dict(t='gesture', g='run'), dict(t='gesture', g='task_view', keys=['cmd', 'r']),
    dict(t='zoom', steps=21), dict(t='zoom', steps=1.5), dict(t='scroll', dx=101),
    dict(t='click', b='back', d=1),
])
def test_trackpad_messages_are_bounded_and_allowlisted(data):
    with pytest.raises(ValueError):
        decode(json.dumps(data))


def test_mock_mode_never_injects_gestures():
    media = MediaController(True)
    media.keyboard = Mock()
    media.execute(dict(t='gesture', g='task_view'))
    media.execute(dict(t='zoom', steps=1))
    media.keyboard.press.assert_not_called()

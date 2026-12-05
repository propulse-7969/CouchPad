"""Allowlisted media and mouse commands; mock mode never injects input."""
import logging
import math
import time

class MediaController:
    def __init__(self, mock: bool, sensitivity: float = 1, acceleration: float = .01) -> None:
        self.mock, self.sensitivity, self.acceleration = mock, sensitivity, acceleration
        self.held: set[str] = set()
        self.last_volume = 0.
        self.remainder = [0., 0.]
        if not mock:
            from pynput import keyboard, mouse
            self.keyboard, self.mouse = keyboard.Controller(), mouse.Controller()
            self.keys = dict(zip(('play_pause','next','prev','vol_up','vol_down','mute'),
                                 (keyboard.Key.media_play_pause, keyboard.Key.media_next, keyboard.Key.media_previous,
                                  keyboard.Key.media_volume_up, keyboard.Key.media_volume_down, keyboard.Key.media_volume_mute)))
            self.keys.update(seek_back=keyboard.Key.left, seek_forward=keyboard.Key.right)
            self.text_keys = {name: getattr(keyboard.Key, name if name != 'escape' else 'esc')
                              for name in ('enter','backspace','tab','escape','space','left','right','up','down')}
            self.buttons = {'left': mouse.Button.left, 'right': mouse.Button.right, 'middle': mouse.Button.middle}
            self.ctrl = keyboard.Key.ctrl
            K = keyboard.Key
            # Windows precision-touchpad gesture equivalents (cmd is the Windows key).
            self.gestures = {
                'task_view': (K.cmd, K.tab), 'show_desktop': (K.cmd, 'd'), 'search': (K.cmd, 's'),
                'app_next': (K.alt, K.tab), 'app_prev': (K.alt, K.shift, K.tab),
                'desktop_next': (K.ctrl, K.cmd, K.right), 'desktop_prev': (K.ctrl, K.cmd, K.left),
            }

    def execute(self, message: dict) -> None:
        """Dispatch a previously validated command."""
        if self.mock:
            logging.debug('Desktop %s', message)
            return
        kind = message['t']
        if kind == 'media':
            if message['a'] in ('vol_up', 'vol_down'):
                now = time.monotonic()
                if now - self.last_volume < .09: return
                self.last_volume = now
            self.keyboard.tap(self.keys[message['a']])
        elif kind == 'text':
            self.keyboard.type(message['text'])
        elif kind == 'key':
            self.keyboard.tap(self.text_keys[message['key']])
        elif kind == 'mouse':
            factor = self.sensitivity * (1 + min(3, math.hypot(message['dx'], message['dy']) * self.acceleration))
            values = [message['dx'] * factor + self.remainder[0], message['dy'] * factor + self.remainder[1]]
            pixels = [int(value) for value in values]
            self.remainder = [value - pixel for value, pixel in zip(values, pixels)]
            self.mouse.move(*pixels)
        elif kind == 'click':
            name = message['b']
            if message['d']:
                self.held.add(name)
                self.mouse.press(self.buttons[name])
            else:
                self.mouse.release(self.buttons[name])
                self.held.discard(name)
        elif kind == 'scroll':
            self.mouse.scroll(message['dx'], message['dy'])
        elif kind == 'zoom':
            self.keyboard.press(self.ctrl)
            try:
                self.mouse.scroll(0, message['steps'])
            finally:
                self.keyboard.release(self.ctrl)
        elif kind == 'gesture':
            self.combo(self.gestures[message['g']])

    def combo(self, keys) -> None:
        """Press keys in order and always release them in reverse, so no modifier sticks."""
        pressed = []
        try:
            for key in keys:
                self.keyboard.press(key)
                pressed.append(key)
        finally:
            for key in reversed(pressed):
                self.keyboard.release(key)

    def reset(self) -> None:
        """Release all mouse buttons held by this application."""
        if not self.mock:
            for name in self.held:
                self.mouse.release(self.buttons[name])
        self.held.clear()
        self.remainder = [0., 0.]
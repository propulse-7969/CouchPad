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
            self.buttons = {'left': mouse.Button.left, 'right': mouse.Button.right}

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
            self.mouse.scroll(0, message['dy'])

    def reset(self) -> None:
        """Release all mouse buttons held by this application."""
        if not self.mock:
            for name in self.held:
                self.mouse.release(self.buttons[name])
        self.held.clear()
        self.remainder = [0., 0.]

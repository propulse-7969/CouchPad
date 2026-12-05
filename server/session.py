"""Single-client state ownership and neutral-on-inactivity failsafe."""
import time
from .gamepad.base import ControllerState, GamepadBackend, deadzone
from .protocol import Message

class Session:
    def __init__(self, backend: GamepadBackend, media, zone: float = .08, timeout: float = .5, clock=time.monotonic) -> None:
        self.backend, self.media = backend, media
        self.zone, self.timeout, self.clock = zone, timeout, clock
        self.state = ControllerState()
        self.last_seen = clock()
        self.neutralized = False

    def reset(self) -> None:
        """Release gamepad and desktop mouse buttons together."""
        self.state = ControllerState()
        self.backend.reset()
        self.media.reset()
        self.neutralized = True

    def expired(self) -> bool:
        """Reset once when the heartbeat lease expires."""
        if not self.neutralized and self.clock() - self.last_seen >= self.timeout:
            self.reset()
            return True
        return False

    def handle(self, message: Message) -> None:
        """Apply one validated input with exactly one gamepad update."""
        self.last_seen = self.clock()
        self.neutralized = False
        data = message.model_dump()
        kind = data['t']
        if kind == 'blur':
            self.reset()
            return
        if kind == 'btn':
            if data['d']: self.state.buttons.add(data['id'])
            else: self.state.buttons.discard(data['id'])
        elif kind == 'stick':
            setattr(self.state, data['id'], deadzone(data['x'], data['y'], self.zone))
        elif kind == 'trig':
            setattr(self.state, data['id'], data['v'])
        elif kind == 'state':
            self.state = ControllerState(set(data['buttons']), deadzone(*data['L'], self.zone), deadzone(*data['R'], self.zone), data['LT'], data['RT'])
        elif kind in ('media','text','key','mouse','click','scroll','zoom','gesture'):
            self.media.execute(data)
            return
        else:
            return
        self.backend.apply(self.state)

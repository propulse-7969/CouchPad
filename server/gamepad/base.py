"""Controller state and portable backend contract."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import math

BUTTONS = 'A B X Y LB RB VIEW MENU GUIDE LS RS DU DD DL DR'.split()


def deadzone(x: float, y: float, zone: float = .08) -> tuple[float, float]:
    """Apply a radial deadzone, preserving direction and full-scale output."""
    radius = math.hypot(x, y)
    if radius <= zone:
        return 0., 0.
    scale = (min(radius, 1.) - zone) / (1 - zone) / radius
    return x * scale, y * scale


@dataclass
class ControllerState:
    buttons: set[str] = field(default_factory=set)
    L: tuple[float, float] = (0., 0.)
    R: tuple[float, float] = (0., 0.)
    LT: float = 0.
    RT: float = 0.

    def snapshot(self) -> dict:
        """Return a JSON-compatible copy."""
        return dict(buttons=sorted(self.buttons), L=self.L, R=self.R, LT=self.LT, RT=self.RT)


class GamepadBackend(ABC):
    name = 'base'

    @abstractmethod
    def apply(self, state: ControllerState) -> None:
        """Commit an entire state in one backend update."""

    def reset(self) -> None:
        """Release all controls."""
        self.apply(ControllerState())

    def close(self) -> None:
        """Release resources and controls."""
        self.reset()

# Other platforms would add a backend implementing apply and close (e.g. Linux evdev/uinput).

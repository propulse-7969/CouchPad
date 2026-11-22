"""Hardware-free backend for development and tests."""
import copy
import logging
from .base import ControllerState, GamepadBackend


class MockBackend(GamepadBackend):
    name = 'mock'

    def __init__(self) -> None:
        self.state = ControllerState()
        self.updates = 0

    def apply(self, state: ControllerState) -> None:
        self.state = copy.deepcopy(state)
        self.updates += 1
        logging.debug('Controller %s', state.snapshot())

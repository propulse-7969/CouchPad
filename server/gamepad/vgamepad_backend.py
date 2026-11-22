"""Windows ViGEm Xbox 360 backend, imported only when selected."""
from .base import ControllerState, GamepadBackend

MAPPING = dict(A='A', B='B', X='X', Y='Y', LB='LEFT_SHOULDER', RB='RIGHT_SHOULDER',
               VIEW='BACK', MENU='START', GUIDE='GUIDE', LS='LEFT_THUMB', RS='RIGHT_THUMB',
               DU='DPAD_UP', DD='DPAD_DOWN', DL='DPAD_LEFT', DR='DPAD_RIGHT')

class VGamepadBackend(GamepadBackend):
    name = 'vgamepad'

    def __init__(self) -> None:
        import vgamepad as vg
        self.pad = vg.VX360Gamepad()
        self.buttons = {key: getattr(vg.XUSB_BUTTON, 'XUSB_GAMEPAD_' + value) for key, value in MAPPING.items()}
        self.notification = None

    def apply(self, state: ControllerState) -> None:
        self.pad.reset()
        for key in state.buttons:
            self.pad.press_button(button=self.buttons[key])
        self.pad.left_joystick_float(x_value_float=state.L[0], y_value_float=state.L[1])
        self.pad.right_joystick_float(x_value_float=state.R[0], y_value_float=state.R[1])
        self.pad.left_trigger_float(value_float=state.LT)
        self.pad.right_trigger_float(value_float=state.RT)
        self.pad.update()

    def listen(self, callback) -> None:
        """Keep the native notification callback alive for the pad's lifetime."""
        def notification(client, target, large_motor, small_motor, led_number, user_data):
            callback(large_motor / 255., small_motor / 255., led_number)
        self.notification = notification
        self.pad.register_notification(callback_function=notification)

    def close(self) -> None:
        if getattr(self, '_closed', False): return
        self._closed = True
        self.reset()
        if self.notification:
            self.pad.unregister_notification()

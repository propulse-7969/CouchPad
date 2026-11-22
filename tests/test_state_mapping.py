import math
from types import SimpleNamespace
import pytest
from server.gamepad.base import ControllerState, deadzone
from server.gamepad.vgamepad_backend import VGamepadBackend

def test_radial_rescale():
    assert deadzone(.04,.04) == (0,0)
    assert deadzone(.54,0) == pytest.approx((.5,0))
    assert deadzone(1,1) == pytest.approx((1/math.sqrt(2),1/math.sqrt(2)))
    assert deadzone(0,-1) == (0,-1)

def test_hardware_mapping_one_update():
    calls=[]
    class Pad:
        def __getattr__(self, key):
            return lambda **values: calls.append((key,values))
    backend=VGamepadBackend.__new__(VGamepadBackend)
    backend.pad=Pad()
    backend.buttons={'A': 4096, 'DR':8}
    backend.apply(ControllerState({'A','DR'},(.25,-.5),(-1,1),.3,1))
    assert calls.count(('update',{})) == 1
    assert ('left_joystick_float',{'x_value_float':.25,'y_value_float':-.5}) in calls
    assert ('right_trigger_float',{'value_float':1}) in calls
    assert ('press_button',{'button':4096}) in calls
    assert ('press_button',{'button':8}) in calls

def test_rumble_normalization_and_signature():
    import inspect
    backend=VGamepadBackend.__new__(VGamepadBackend)
    captured=[]
    backend.pad=SimpleNamespace(register_notification=lambda **kw:captured.append(kw['callback_function']))
    output=[]
    backend.listen(lambda *args:output.append(args))
    callback=captured[0]
    assert list(inspect.signature(callback).parameters)==['client','target','large_motor','small_motor','led_number','user_data']
    callback(None,None,255,0,1,None)
    assert output == [(1,0,1)]

"""V1 JSON protocol: t discriminates messages; stick Y is positive upwards.

state replaces all inputs, with omitted fields neutral. ping also acts as a
150 ms heartbeat. Server sends welcome, pong, rumble, player and error objects.
Unknown keys, controls, nonfinite numbers and oversized values are rejected.
"""
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

ButtonId = Literal['A','B','X','Y','LB','RB','VIEW','MENU','GUIDE','LS','RS','DU','DD','DL','DR']
Axis = Annotated[float, Field(ge=-1, le=1, allow_inf_nan=False)]
TriggerValue = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]

class Message(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Hello(Message):
    t: Literal['hello']
    v: Literal[1]
    client: str = Field(default='', max_length=256)

class Button(Message):
    t: Literal['btn']
    id: ButtonId
    d: Literal[0,1]

class Stick(Message):
    t: Literal['stick']
    id: Literal['L','R']
    x: Axis
    y: Axis

class Trigger(Message):
    t: Literal['trig']
    id: Literal['LT','RT']
    v: TriggerValue

class State(Message):
    t: Literal['state']
    buttons: list[ButtonId] = Field(default_factory=list, max_length=16)
    L: tuple[Axis,Axis] = (0,0)
    R: tuple[Axis,Axis] = (0,0)
    LT: TriggerValue = 0
    RT: TriggerValue = 0

class Media(Message):
    t: Literal['media']
    a: Literal['play_pause','next','prev','vol_up','vol_down','mute','seek_back','seek_forward']

class Text(Message):
    t: Literal['text']
    text: str = Field(min_length=1, max_length=512, pattern=r'^[^\x00-\x1f\x7f]*$')

class Key(Message):
    t: Literal['key']
    key: Literal['enter','backspace','tab','escape','space','left','right','up','down']

class Mouse(Message):
    t: Literal['mouse']
    dx: Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)]
    dy: Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)]

class Click(Message):
    t: Literal['click']
    b: Literal['left','right','middle']
    d: Literal[0,1]

WheelNotches = Annotated[float, Field(ge=-100, le=100, allow_inf_nan=False)]

class Scroll(Message):
    """Wheel notches; fractions give precision-touchpad smooth scrolling. Positive dy is up, dx right."""
    t: Literal['scroll']
    dx: WheelNotches = 0
    dy: WheelNotches = 0

class Zoom(Message):
    """Pinch: Ctrl + wheel notches, positive zooms in."""
    t: Literal['zoom']
    steps: Annotated[int, Field(ge=-20, le=20)]

class Gesture(Message):
    """Allowlisted multi-finger trackpad gestures; the server owns the key combinations."""
    t: Literal['gesture']
    g: Literal['task_view','show_desktop','app_next','app_prev','desktop_next','desktop_prev','search']

class Ping(Message):
    t: Literal['ping']
    ts: Annotated[float, Field(allow_inf_nan=False)]

class Blur(Message):
    t: Literal['blur']

adapter = TypeAdapter(Annotated[Union[Hello,Button,Stick,Trigger,State,Media,Text,Key,Mouse,Click,Scroll,Zoom,Gesture,Ping,Blur], Field(discriminator='t')])

def decode(raw: str) -> Message:
    """Parse one bounded protocol message."""
    if len(raw) > 4096:
        raise ValueError('Message too large')
    return adapter.validate_json(raw)

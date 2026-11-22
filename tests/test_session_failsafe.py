from server.gamepad.base import ControllerState
from server.gamepad.mock_backend import MockBackend
from server.media import MediaController
from server.protocol import decode
from server.session import Session

def make_session():
    now=[0.]
    backend=MockBackend()
    session=Session(backend,MediaController(True),clock=lambda:now[0])
    return session,backend,now

def test_timeout_with_fake_clock():
    session,backend,now=make_session()
    session.handle(decode('{"t":"state","buttons":["A","RB"],"L":[1,0],"RT":1}'))
    assert backend.updates == 1
    now[0]=.499
    assert not session.expired()
    now[0]=.5
    assert session.expired()
    assert backend.state == ControllerState()
    updates=backend.updates
    assert not session.expired()
    assert backend.updates == updates

def test_heartbeat_renews_lease_and_blur_resets():
    session,backend,now=make_session()
    session.handle(decode('{"t":"btn","id":"A","d":1}'))
    now[0]=.4
    session.handle(decode('{"t":"ping","ts":4}'))
    now[0]=.8
    assert not session.expired()
    session.handle(decode('{"t":"blur"}'))
    assert backend.state == ControllerState()

def test_snapshot_releases_missing_buttons():
    session,backend,_=make_session()
    session.handle(decode('{"t":"btn","id":"A","d":1}'))
    session.handle(decode('{"t":"state"}'))
    assert backend.state == ControllerState()

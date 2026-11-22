from server.desktop import data_directory
from server.gamepad.vgamepad_backend import VGamepadBackend


def test_desktop_data_survives_executable_relocation(monkeypatch, tmp_path):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    assert data_directory() == tmp_path / 'CouchPad'


def test_backend_close_is_idempotent():
    calls = []
    backend = VGamepadBackend.__new__(VGamepadBackend)
    backend.notification = True
    backend.reset = lambda: calls.append('reset')
    class Pad:
        def unregister_notification(self): calls.append('unregister')
    backend.pad = Pad()
    backend.close()
    backend.close()
    assert calls == ['reset', 'unregister']

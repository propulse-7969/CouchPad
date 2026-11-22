"""Optional real-socket smoke check: python -m tests.smoke_server is not required.

Run directly from the repository with python tests/smoke_server.py.
Uses only project dependencies and the standard library.
"""
import asyncio
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from websockets.asyncio.client import connect
from server.app import create_app
from server.config import Settings
from server.gamepad.mock_backend import MockBackend
from server.media import MediaController

def main():
    """Check ES module syntax and real HTTP/WebSocket transport."""
    for source in Path('static/js').rglob('*.js'):
        subprocess.run(['node', '--input-type=module', '--check'], input=source.read_bytes(), check=True)
    backend=MockBackend()
    app=create_app(Settings(),backend,MediaController(True),'smoke-token')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error',access_log=False))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        deadline=time.monotonic()+5
        while not server.started:
            if time.monotonic()>deadline: raise RuntimeError('Server did not start')
            time.sleep(.03)
        for route in ['/', '/debug', '/static/js/main.js', '/static/style.css', '/static/manifest.webmanifest']:
            with urlopen(f'http://127.0.0.1:{port}{route}',timeout=2) as response:
                assert response.status==200 and response.read()
        async def exercise():
            async with connect(f'ws://127.0.0.1:{port}/ws?t=smoke-token') as ws:
                assert json.loads(await ws.recv())['backend']=='mock'
                await ws.send(json.dumps(dict(t='state',buttons=['A'],L=[1,0],RT=1)))
                await ws.send(json.dumps(dict(t='ping',ts=123)))
                assert json.loads(await ws.recv())==dict(t='pong',ts=123)
                with urlopen(f'http://127.0.0.1:{port}/api/state?t=smoke-token',timeout=2) as response:
                    state=json.load(response)['state']
                assert state['buttons']==['A'] and state['RT']==1
        asyncio.run(exercise())
        print('All JavaScript modules parse; HTTP assets and real WebSocket input pass.')
    finally:
        server.should_exit=True
        thread.join(timeout=5)
    assert not backend.state.buttons and backend.state.RT==0

if __name__=='__main__': main()

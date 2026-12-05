"""Optional real-socket smoke check: python -m tests.smoke_server is not required.

Run directly from the repository with python tests/smoke_server.py.
Uses only project dependencies and the standard library.
"""
import asyncio
from contextlib import suppress
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
from server.app import ControllerLink, create_app
from server.config import Settings
from server.gamepad.mock_backend import MockBackend
from server.media import MediaController

def main():
    """Check ES module syntax and real HTTP/WebSocket transport."""
    for source in Path('static/js').rglob('*.js'):
        subprocess.run(['node', '--input-type=module', '--check'], input=source.read_bytes(), check=True)
    backend=MockBackend()
    link=ControllerLink()
    app=create_app(Settings(),backend,MediaController(True),'smoke-token',link,cooldown=1.5)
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
        for route in ['/', '/ABC234', '/debug', '/static/js/main.js', '/static/style.css', '/static/manifest.webmanifest', '/static/couchpad.ico', '/api/state?t=smoke-token']:
            with urlopen(f'http://127.0.0.1:{port}{route}',timeout=2) as response:
                assert response.status==200 and response.read()
                assert 'no-store' in response.headers['Cache-Control'], route  # nothing is kept on the phone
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
        async def laptop_disconnects():
            agent={'User-Agent':'Mozilla/5.0 (Linux; Android 14; Pixel 7) Chrome/120 Mobile'}
            async with connect(f'ws://127.0.0.1:{port}/ws?t=smoke-token',additional_headers=agent) as ws:
                await ws.recv()
                await ws.send(json.dumps(dict(t='btn',id='B',d=1)))
                await asyncio.sleep(.1)
                info=link.status()
                assert info and info['device']=='Pixel 7' and info['host']=='127.0.0.1', info
                await asyncio.to_thread(link.disconnect)  # the desktop window's button, from another thread
                try:
                    while True: await ws.recv()
                except ConnectionClosed as closed: assert closed.rcvd.code==4411, closed.rcvd
            await asyncio.sleep(.1)
            assert link.status() is None and not backend.state.buttons  # released and shown as waiting
            assert link.last_kick['device']=='Pixel 7'
            # An outdated page that reconnects right away is refused during the cooldown, with the wait in the reason.
            async with connect(f'ws://127.0.0.1:{port}/ws?t=smoke-token') as ws:
                try: await ws.recv(); raise AssertionError('reconnected during cooldown')
                except ConnectionClosed as closed: assert closed.rcvd.code==4411 and 'Try again in' in closed.rcvd.reason, closed.rcvd
            await asyncio.sleep(1.6)
            async with connect(f'ws://127.0.0.1:{port}/ws?t=smoke-token') as ws:  # after the cooldown: welcome back
                assert json.loads(await ws.recv())['t']=='welcome'
        asyncio.run(laptop_disconnects())
        def pair(code):
            request=Request(f'http://127.0.0.1:{port}/api/pair',data=json.dumps(dict(code=code)).encode(),headers={'Content-Type':'application/json'})
            try:
                with urlopen(request,timeout=2) as response: return response.status
            except HTTPError as error: return error.code
        assert pair('SMOKE-TOKEN')==200 and pair('smoke token')==200  # case, spaces, dashes forgiven
        link.disconnect(); time.sleep(.2)
        assert pair('SMOKE-TOKEN')==200  # nobody was connected, so no cooldown starts
        async def connect_then_kick():
            async with connect(f'ws://127.0.0.1:{port}/ws?t=smoke-token') as ws:
                await ws.recv(); await asyncio.to_thread(link.disconnect)
                with suppress(ConnectionClosed):
                    while True: await ws.recv()
        asyncio.run(connect_then_kick())
        assert pair('SMOKE-TOKEN')==403  # entering the code again during the cooldown is refused too
        time.sleep(1.6)
        assert pair('SMOKE-TOKEN')==200
        with urlopen(f'http://127.0.0.1:{port}/ABC234',timeout=2) as response:  # code typed into the address
            assert response.status==200 and b'pair-code' in response.read()
        try: urlopen(f'http://127.0.0.1:{port}/api/state?t=WRONG1',timeout=2)
        except HTTPError as error: assert 'no-store' in error.headers['Cache-Control']  # error replies too
        assert [pair('WRONG1') for _ in range(4)]==[401]*4
        assert pair('SMOKE-TOKEN')==429  # locked out after five wrong codes, even with the right one
        async def locked_socket():
            async with connect(f'ws://127.0.0.1:{port}/ws?t=smoke-token') as ws:
                await ws.recv()
        try: asyncio.run(locked_socket())
        except ConnectionClosed as closed: assert closed.rcvd.code==4429
        else: raise AssertionError('locked-out WebSocket was accepted')
        print('All JavaScript modules parse; HTTP assets and real WebSocket input pass.')
    finally:
        server.should_exit=True
        thread.join(timeout=5)
    assert not backend.state.buttons and backend.state.RT==0

if __name__=='__main__': main()

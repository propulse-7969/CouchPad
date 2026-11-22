"""HTTP assets, authenticated WebSockets and exclusive controller ownership."""
import asyncio
from contextlib import asynccontextmanager, suppress
import logging
from pathlib import Path
import secrets
import time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from .config import Settings
from .protocol import decode
from .session import Session

STATIC = Path(__file__).resolve().parent.parent / 'static'

def create_app(settings: Settings, backend, media, token: str) -> FastAPI:
    """Build an application with explicit dependencies for hardware-free tests."""
    active = None
    guard = asyncio.Lock()
    rumble_at = 0.
    rumble_queue = None
    loop = None

    def queue_rumble(large, small, player):
        nonlocal rumble_at
        now = time.monotonic()
        if (large or small) and now - rumble_at < .05: return
        rumble_at = now
        if active and rumble_queue is not None:
            if rumble_queue.full(): rumble_queue.get_nowait()
            rumble_queue.put_nowait((active, large, small, player))

    async def rumble_worker():
        while True:
            owner, large, small, player = await rumble_queue.get()
            if active is owner:
                try:
                    await owner[0].send_json(dict(t='rumble', l=large, s=small))
                    await owner[0].send_json(dict(t='player', n=player))
                except (RuntimeError, WebSocketDisconnect): pass

    @asynccontextmanager
    async def lifespan(app):
        nonlocal loop, rumble_queue
        loop = asyncio.get_running_loop()
        rumble_queue = asyncio.Queue(maxsize=8)
        if hasattr(backend, 'listen'):
            backend.listen(lambda l, s, p: loop.call_soon_threadsafe(queue_rumble, l, s, p) if not loop.is_closed() else None)
        task = asyncio.create_task(rumble_worker())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError): await task
            media.reset()
            backend.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.mount('/static', StaticFiles(directory=STATIC), name='static')

    @app.get('/')
    async def index():
        return FileResponse(STATIC / 'index.html', headers={'Cache-Control': 'no-store'})

    @app.get('/debug')
    async def debug():
        return FileResponse(STATIC / 'debug.html')

    @app.get('/api/state')
    async def state(t: str = ''):
        if not secrets.compare_digest(t, token): return JSONResponse({'error': 'Unauthorized'}, status_code=401)
        return dict(backend=backend.name, connected=active is not None,
                    state=active[1].state.snapshot() if active else Session(backend, media).state.snapshot())

    @app.websocket('/ws')
    async def websocket(ws: WebSocket):
        nonlocal active
        await ws.accept()
        if not secrets.compare_digest(ws.query_params.get('t', ''), token):
            await ws.close(code=4401)
            return
        async with guard:
            if active:
                if not settings.allow_takeover:
                    await ws.send_json(dict(t='error', msg='Another controller is connected.'))
                    await ws.close(code=4409)
                    return
                previous = active
                active = None
                previous[1].reset()
                await previous[0].close(code=4410)
            session = Session(backend, media, settings.deadzone, settings.timeout)
            owner = (ws, session)
            active = owner
            session.reset()
        logging.info('Controller connected: %s; %s', ws.client.host if ws.client else '?', ws.headers.get('user-agent', '')[:256])
        await ws.send_json(dict(t='welcome', backend=backend.name, version=1))

        async def watchdog():
            while active is owner:
                await asyncio.sleep(.025)
                session.expired()

        task = asyncio.create_task(watchdog())
        try:
            while active is owner:
                raw = await ws.receive_text()
                if active is not owner: break
                try:
                    message = decode(raw)
                except ValueError:
                    await ws.send_json(dict(t='error', msg='Invalid input message.'))
                    continue
                logging.debug('Input %s', message.model_dump())
                session.handle(message)
                if message.t == 'ping': await ws.send_json(dict(t='pong', ts=message.ts))
        except WebSocketDisconnect:
            pass
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError): await task
            if active is owner:
                active = None
                session.reset()
            logging.info('Controller disconnected')
    return app

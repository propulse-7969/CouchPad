"""HTTP assets, authenticated WebSockets and exclusive controller ownership."""
import asyncio
from contextlib import asynccontextmanager, suppress
import logging
import mimetypes
from pathlib import Path
import re
import time
from typing import Annotated
from fastapi import Body, FastAPI, Path as PathParam, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from .config import Settings
from .pairing import CODE_PATTERN, LockedOut, PairingGuard
from .protocol import decode
from .session import Session

STATIC = Path(__file__).resolve().parent.parent / 'static'
# Python reads these from the Windows registry, where other software sometimes maps .js to text/plain;
# browsers then refuse to run the page's modules. Pin the types the phone app needs.
for _type, _extension in (('text/javascript', '.js'), ('text/css', '.css'), ('font/woff2', '.woff2'),
                          ('application/manifest+json', '.webmanifest'), ('image/x-icon', '.ico')):
    mimetypes.add_type(_type, _extension)


def device_name(user_agent: str) -> str:
    """A friendly name for the connected phone, from its browser's user agent."""
    for name in ('iPhone', 'iPad'):
        if name in user_agent: return name
    model = re.search(r'Android [\d.]+; ([^;)]+?)(?: Build/|\))', user_agent)
    if model and len(model.group(1).strip()) > 2: return model.group(1).strip()  # Chrome reduces it to "K"
    return 'Android phone' if 'Android' in user_agent else 'Browser'


class ControllerLink:
    """Thread-safe view of the connected phone for the desktop window, plus a way to disconnect it."""

    def __init__(self) -> None:
        self.info: dict | None = None
        self.last_kick: dict | None = None  # {'device', 'until' (epoch)} while a disconnected phone cools down
        self.kick = None  # set by the running app: schedules a disconnect on the server's event loop

    def status(self) -> dict | None:
        return self.info

    def disconnect(self) -> bool:
        return bool(self.kick and self.info and self.kick())

NO_STORE = {'Cache-Control': 'no-store, max-age=0', 'Pragma': 'no-cache', 'Expires': '0'}

def create_app(settings: Settings, backend, media, token: str, link: ControllerLink | None = None,
               cooldown: float = 15.) -> FastAPI:
    """Build an application with explicit dependencies for hardware-free tests."""
    active = None
    guard = asyncio.Lock()
    pairing = PairingGuard(token)
    link = link or ControllerLink()
    cooling: dict[str, float] = {}  # host -> monotonic time its laptop-side disconnect cooldown ends

    def cooldown_left(host: str) -> int:
        """Whole seconds until a phone disconnected from the laptop may reconnect (0 = it may now)."""
        left = cooling.get(host, 0.) - time.monotonic()
        if left <= 0:
            cooling.pop(host, None)
            return 0
        return int(left) + 1

    async def kick() -> None:
        """Disconnect the phone from the laptop side. 4411 tells it not to reconnect by itself, and the
        cooldown refuses it for a while even if an outdated page tries anyway."""
        nonlocal active
        async with guard:
            if not active: return
            owner, active = active, None
            info, link.info = link.info, None
            if info:
                cooling[info['host']] = time.monotonic() + cooldown
                link.last_kick = dict(device=info['device'], until=time.time() + cooldown)
            owner[1].reset()
            logging.info('Controller disconnected from the laptop')
            with suppress(RuntimeError, WebSocketDisconnect): await owner[0].close(code=4411)

    def schedule_kick() -> bool:
        if loop is None or loop.is_closed(): return False
        asyncio.run_coroutine_threadsafe(kick(), loop)
        return True
    link.kick = schedule_kick

    def authorize(client, given: str):
        """None when the code is right, otherwise the error response to send."""
        host = client.host if client else '?'
        try:
            if pairing.check(host, given): return None
        except LockedOut as error:
            logging.warning('Pairing locked out for %s', host)
            return JSONResponse({'error': str(error), 'retry': int(error.retry) + 1}, status_code=429,
                                headers={'Retry-After': str(int(error.retry) + 1)})
        logging.info('Wrong pairing code from %s', host)
        return JSONResponse({'error': "That code doesn't match."}, status_code=401)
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

    @app.middleware('http')
    async def never_cache(request: Request, call_next):
        """Nothing the controller serves is kept on the phone: pages, scripts, styles and API replies alike.
        Every visit loads fresh from the laptop, and an updated app is never mixed with old files."""
        response = await call_next(request)
        response.headers.update(NO_STORE)
        return response

    @app.get('/')
    async def index():
        return FileResponse(STATIC / 'index.html')

    @app.get('/debug')
    async def debug():
        return FileResponse(STATIC / 'debug.html')

    @app.get('/{code}')
    async def code_link(code: Annotated[str, PathParam(pattern=CODE_PATTERN)]):
        """http://laptop:8765/ABC234 — the code typed straight into the address; the page picks it up."""
        return FileResponse(STATIC / 'index.html')

    @app.post('/api/pair')
    async def pair(request: Request, code: Annotated[str, Body(embed=True, max_length=64)]):
        """Check a typed code before the phone starts, so a typo gets a clear answer."""
        if denied := authorize(request.client, code): return denied
        if wait := cooldown_left(request.client.host if request.client else '?'):
            return JSONResponse({'error': f'Disconnected from the laptop. Try again in {wait} s.', 'retry': wait},
                                status_code=403, headers={'Retry-After': str(wait)})
        return {'ok': True}

    @app.get('/api/state')
    async def state(request: Request, t: str = ''):
        if denied := authorize(request.client, t): return denied
        return dict(backend=backend.name, connected=active is not None,
                    state=active[1].state.snapshot() if active else Session(backend, media).state.snapshot())

    @app.websocket('/ws')
    async def websocket(ws: WebSocket):
        nonlocal active
        await ws.accept()
        if denied := authorize(ws.client, ws.query_params.get('t', '')):
            await ws.close(code=4429 if denied.status_code == 429 else 4401)
            return
        if wait := cooldown_left(ws.client.host if ws.client else '?'):
            logging.info('Refused reconnect during cooldown (%d s left)', wait)
            await ws.close(code=4411, reason=f'Disconnected from the laptop. Try again in {wait} s.')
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
            agent = ws.headers.get('user-agent', '')[:256]
            link.info = dict(device=device_name(agent), host=ws.client.host if ws.client else '?', since=time.time())
        logging.info('Controller connected: %s; %s', link.info['host'], agent)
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
                try:
                    session.handle(message)
                except OSError as error:
                    await ws.send_json(dict(t='error', msg=str(error)))
                    continue
                if message.t == 'ping': await ws.send_json(dict(t='pong', ts=message.ts))
        except WebSocketDisconnect:
            pass
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError): await task
            if active is owner:
                active = None
                link.info = None
                session.reset()
            logging.info('Controller disconnected')
    return app

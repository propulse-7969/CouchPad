"""Tray lifecycle, pairing window, logging and frozen-package diagnostics."""
import argparse
import ctypes
from logging.handlers import RotatingFileHandler
import logging
import os
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlencode
import webbrowser

from . import __version__
from .app import STATIC, ControllerLink, create_app
from .config import Settings, SettingsError
from .gamepad.mock_backend import MockBackend
from .media import MediaController
from .net import certificate, lan_ip
from .pair_window import PairingWindow
from .pairing import display, new_code, normalize
from .updater import IdleTimer, Updater, launch_installer, release_notes_url, remove_stale


def data_directory() -> Path:
    """Store writable state outside the executable and extraction directory."""
    return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'CouchPad'


def self_test(report: Path) -> None:
    """Check frozen imports, Tk, native tray structures and bundled assets."""
    import json
    import tkinter
    import qrcode
    import pynput.keyboard._win32
    import pynput.mouse._win32
    import importlib.util
    import uvicorn.protocols.websockets.websockets_sansio_impl
    from .win_tray import NotifyIconData
    assert (STATIC / 'index.html').is_file()
    assert (STATIC / 'js' / 'main.js').is_file()
    assert (STATIC / 'couchpad.ico').is_file()
    assert qrcode.QRCode
    # vgamepad must be bundled with its client DLL. Importing it connects to the ViGEmBus driver,
    # which build machines (and PCs before setup) don't have, so that is reported, not required.
    spec = importlib.util.find_spec('vgamepad')
    assert spec and spec.origin, 'vgamepad is not bundled'
    client = Path(spec.origin).parent / 'win' / 'vigem' / 'client' / 'x64' / 'ViGEmClient.dll'
    assert client.is_file(), f'ViGEmClient.dll is not bundled ({client})'
    try:
        import vgamepad
        driver = bool(vgamepad.VX360Gamepad)
    except Exception:
        driver = False
    root = tkinter.Tk()
    root.withdraw()
    from .win_tray import WindowsTray
    invoked = []
    tray = WindowsTray(root, [('Pair', lambda: invoked.append(True))])
    tray.user.PostMessageW(tray.hwnd, tray.callback_message, 0, 0x203)
    deadline = time.monotonic() + 2
    while not invoked and time.monotonic() < deadline:
        root.update()
        time.sleep(.01)
    assert invoked, 'Tray double-click callback was not delivered'
    tray.set_tip('CouchPad — self-test')
    tray.close()
    from .pair_window import PairingWindow
    window = PairingWindow(root, code='ABC234', port=1, scheme='http', fallback_host='127.0.0.1', fixed_host=None,
                           preview=True, link=ControllerLink(), icon_path=STATIC / 'couchpad.ico')
    root.update()
    assert window.exists() and window.logo is not None, 'Pairing window or its logo did not render'
    window.close()
    root.destroy()
    import asyncio
    import socket
    from urllib.request import urlopen
    from websockets.asyncio.client import connect
    import uvicorn
    backend = MockBackend()
    app = create_app(Settings(), backend, MediaController(True), 'diagnostic-token')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port,
                           log_config=None, access_log=False, ws='websockets-sansio',
                           timeout_graceful_shutdown=1))
    worker = threading.Thread(target=server.run, daemon=True)
    worker.start()
    try:
        deadline = time.monotonic() + 8
        while not server.started:
            if not worker.is_alive() or time.monotonic() > deadline:
                raise RuntimeError('Packaged server did not start')
            time.sleep(.025)
        with urlopen(f'http://127.0.0.1:{port}/', timeout=2) as response:
            assert b'CouchPad' in response.read()
        async def check_input() -> None:
            async with connect(f'ws://127.0.0.1:{port}/ws?t=diagnostic-token') as ws:
                assert json.loads(await ws.recv())['backend'] == 'mock'
                await ws.send(json.dumps({'t': 'btn', 'id': 'A', 'd': 1}))
                await ws.send(json.dumps({'t': 'ping', 'ts': 123}))
                assert json.loads(await ws.recv()) == {'t': 'pong', 'ts': 123}
                assert backend.state.buttons == {'A'}
        asyncio.run(check_input())
    finally:
        server.should_exit = True
        worker.join(timeout=5)
    assert not worker.is_alive() and not backend.state.buttons
    report.write_text(json.dumps({'ok': True, 'frozen': bool(getattr(sys, 'frozen', False)),
                                 'assets': str(STATIC), 'tray_structure_bytes': ctypes.sizeof(NotifyIconData),
                                 'tray_callback': True, 'window': True, 'http': True, 'websocket': True,
                                 'shutdown_neutral': True, 'driver': driver}), encoding='utf-8')


def main() -> None:
    """Start the LAN server in a worker and keep the main thread in Tk."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=['mock', 'vgamepad'], default='vgamepad')
    parser.add_argument('--port', type=int)
    parser.add_argument('--host')
    parser.add_argument('--https', action='store_true')
    parser.add_argument('--self-test', type=Path, help=argparse.SUPPRESS)
    # Passed by the installer after a silent update, so the app can say "Updated to x.y.z".
    parser.add_argument('--updated', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.self_test:
        try: self_test(args.self_test)
        except BaseException:
            import traceback
            args.self_test.write_text(traceback.format_exc(), encoding='utf-8')
            raise
        return
    import tkinter as tk
    from tkinter import messagebox
    if sys.platform != 'win32':
        raise RuntimeError('The tray launcher requires Windows.')
    try:  # crisp text and icons on scaled displays; the window follows Windows' scaling itself
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    root.withdraw()
    root.title('CouchPad')
    try:
        root.iconbitmap(default=str(STATIC / 'couchpad.ico'))  # pairing window and dialogs
    except tk.TclError:
        pass
    folder = data_directory()
    folder.mkdir(parents=True, exist_ok=True)
    log_path = folder / 'couchpad.log'
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    # One CouchPad per Windows session. Right after an update the setup relaunches us while the old
    # copy may still be finishing its exit, so wait for it instead of giving up.
    deadline = time.monotonic() + (20 if args.updated else 0)
    while True:
        mutex = kernel.CreateMutexW(None, False, 'Local\\CouchPad.Tray')
        if not mutex: raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
            break
        kernel.CloseHandle(mutex)  # don't keep the other copy's mutex alive while waiting
        if time.monotonic() >= deadline:
            try:
                with log_path.open('a', encoding='utf-8') as log:
                    log.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} INFO Another CouchPad is already running; '
                              f'this one exits{" (after waiting 20 s following an update)" if args.updated else ""}\n')
            except OSError:
                pass
            if not args.updated:
                messagebox.showinfo('CouchPad is already running', 'Use the CouchPad icon in the system tray (including the hidden icons arrow).')
            root.destroy()
            return
        time.sleep(.25)
    os.chdir(folder)
    handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=2, encoding='utf-8')
    logging.basicConfig(level=logging.INFO, handlers=[handler], format='%(asctime)s %(levelname)s %(message)s', force=True)
    server = worker = backend = media = tray = updater = None
    errors: list[str] = []
    stopping = False
    pair_window = None
    announce_update = args.updated  # the "Updated to x.y.z" banner, until its OK is clicked
    try:
        settings = Settings.load(folder / 'config.json')
        if args.port is not None:
            settings = Settings.model_validate({**settings.model_dump(), 'port': args.port})
        host = args.host or lan_ip()
        token = normalize(settings.token) if settings.token else new_code()
        if args.backend == 'mock': backend = MockBackend()
        else:
            from .gamepad.vgamepad_backend import VGamepadBackend
            backend = VGamepadBackend()
        media = MediaController(args.backend == 'mock', settings.mouse_sensitivity, settings.mouse_acceleration)
        link = ControllerLink()
        app = create_app(settings, backend, media, token, link)
        updater = Updater(folder / 'updates', manifest_url=settings.update_url)
        remove_stale(updater.folder)  # setups for this version or older (e.g. the one that just installed us)
        import uvicorn
        options = {}
        if args.https:
            cert, key = certificate(host)
            options.update(ssl_certfile=cert, ssl_keyfile=key)
        server = uvicorn.Server(uvicorn.Config(app, host='0.0.0.0', port=settings.port,
                                log_config=None, access_log=False, ws_max_size=4096,
                                ws='websockets-sansio', timeout_graceful_shutdown=1, **options))
        base = f'{"https" if args.https else "http"}://{host}:{settings.port}'
        url = f'{base}/?{urlencode({"t": token})}'

        def serve() -> None:
            try: server.run()
            except BaseException as error:
                logging.exception('Server failed')
                errors.append(str(error))

        worker = threading.Thread(target=serve, name='CouchPad-server', daemon=False)
        worker.start()

        def show_pairing() -> None:
            nonlocal pair_window
            if stopping: return
            if pair_window is not None and pair_window.exists():
                pair_window.show()
                return
            pair_window = PairingWindow(root, code=token, port=settings.port, scheme='https' if args.https else 'http',
                                        fallback_host=host, fixed_host=args.host or (host if args.https else None),
                                        preview=args.backend == 'mock', link=link, icon_path=STATIC / 'couchpad.ico',
                                        updater=updater, auto_update=settings.auto_update,
                                        just_updated=announce_update, on_updated_dismissed=update_announced,
                                        actions=actions)

        def update_announced() -> None:
            nonlocal announce_update
            announce_update = False

        def window_visible() -> bool:
            return pair_window is not None and pair_window.exists() and bool(pair_window.window.winfo_viewable())

        def check_for_updates() -> None:
            """Open the window too: its banner shows the check's progress and result, which a
            notification can't promise (Windows hides them in Do Not Disturb, or if turned off)."""
            show_pairing()
            updater.check_now()

        def stop() -> None:
            nonlocal stopping
            if stopping: return
            stopping = True
            server.should_exit = True
            if pair_window is not None and pair_window.exists(): pair_window.close()

        def check_server() -> None:
            if not worker.is_alive():
                if not stopping:
                    messagebox.showerror('CouchPad stopped', 'The server could not stay running. Check whether port ' + str(settings.port) + ' is already in use.\n\n' + '\n'.join(errors) + '\n\nLog: ' + str(log_path))
                root.quit()
                return
            root.after(200, check_server)

        # One list for the tray menu and the window's Settings dialog: (heading, [(label, command[, enabled])]).
        actions = [('Phone', [('Disconnect phone', link.disconnect, lambda: link.status() is not None)]),
                   ('Updates', [('Check for updates', check_for_updates),
                                (f"What's new in {__version__}", lambda: webbrowser.open(release_notes_url(__version__)))]),
                   ('Troubleshooting', [('Open controller monitor', lambda: webbrowser.open(url.replace('/?', '/debug?'))),
                                        ('Open log folder', lambda: os.startfile(folder))]),
                   (None, [('Exit CouchPad', stop)])]
        from .win_tray import WindowsTray
        tray = WindowsTray(root, [('Open CouchPad', show_pairing)]
                           + [(label, command) for _, items in actions for label, command, *_ in items])
        root.protocol('WM_DELETE_WINDOW', stop)
        root.after(200, check_server)
        tip = None
        idle = IdleTimer()

        def install_update(snap: dict) -> None:
            """Hand over to the downloaded setup and exit; it replaces CouchPad and relaunches it."""
            updater.installing = True
            try:
                launch_installer(snap['path'], updater.folder / f'update-{snap["version"]}.log')
            except OSError as error:
                updater.installing = updater.install_requested = False
                logging.exception('Could not start the update')
                tray.notify("CouchPad couldn't update", str(error))
                return
            logging.info('Installing CouchPad %s', snap['version'])
            root.after(1500, stop)  # long enough for the window to say "Installing…"

        def tick() -> None:
            """Once a second on Tk's thread: tray hover text, update notifications, and installing when idle."""
            nonlocal tip
            if stopping: return
            info = link.status()
            text = f'CouchPad — connected: {info["device"]}' if info else f'CouchPad — waiting · code {display(token)}'
            if text != tip:
                tray.set_tip(text)
                tip = text
            while not updater.events.empty():
                kind, detail = updater.events.get()
                if window_visible():
                    continue  # the window's banner already shows it
                if kind == 'available':
                    when = ('It installs by itself when no phone is connected.' if settings.auto_update or detail.required
                            else 'Open CouchPad and click Update now.')
                    tray.notify(f'CouchPad {detail.version} is ready', when)
                elif kind == 'up_to_date':
                    tray.notify('CouchPad is up to date', f'You have the latest version, {detail}.')
                else:
                    tray.notify("Couldn't check for updates", detail)
            snap = updater.snapshot()
            if snap['state'] == 'ready' and not updater.installing:
                unused = info is None and not window_visible()
                if updater.install_requested or ((settings.auto_update or snap['required']) and idle.tick(unused)):
                    install_update(snap)
            root.after(1000, tick)

        tick()
        updater.start()
        if args.updated:
            tray.notify(f'Updated to CouchPad {__version__}', "Click to see what's new.")
        deadline = time.monotonic() + 15

        def ready() -> None:
            if stopping or not worker.is_alive(): return
            if server.started: show_pairing()
            elif time.monotonic() > deadline:
                messagebox.showerror('CouchPad startup timeout', f'See {log_path} for details.')
                stop()
            else: root.after(100, ready)

        root.after(100, ready)
        root.mainloop()
    except SettingsError as error:
        logging.error('Desktop startup failed: %s', error)
        messagebox.showerror('CouchPad settings problem', f'{error}\n\nLog: {log_path}')
    except Exception as error:
        logging.exception('Desktop startup failed')
        messagebox.showerror('CouchPad could not start', f'{error}\n\nFor the real controller, install ViGEmBus.\nTry --backend mock for a preview.\n\nLog: {log_path}')
    finally:
        if updater: updater.close()
        if server: server.should_exit = True
        if worker: worker.join(timeout=8)
        if tray: tray.close()
        if not worker or not worker.is_alive():
            if media: media.reset()
            if backend: backend.close()
        root.destroy()
        kernel.CloseHandle(mutex)


if __name__ == '__main__':
    main()

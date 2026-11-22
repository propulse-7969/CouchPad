"""Tray lifecycle, pairing window, logging and frozen-package diagnostics."""
import argparse
import ctypes
from logging.handlers import RotatingFileHandler
import logging
import os
from pathlib import Path
import secrets
import sys
import threading
import time
from urllib.parse import urlencode
import webbrowser

from .app import STATIC, create_app
from .config import Settings
from .gamepad.mock_backend import MockBackend
from .media import MediaController
from .net import certificate, lan_ip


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
    import vgamepad
    import uvicorn.protocols.websockets.websockets_sansio_impl
    from .win_tray import NotifyIconData
    assert (STATIC / 'index.html').is_file()
    assert (STATIC / 'js' / 'main.js').is_file()
    assert qrcode.QRCode and vgamepad.VX360Gamepad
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
    tray.close()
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
                                 'tray_callback': True, 'http': True, 'websocket': True,
                                 'shutdown_neutral': True}), encoding='utf-8')


def main() -> None:
    """Start the LAN server in a worker and keep the main thread in Tk."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=['mock', 'vgamepad'], default='vgamepad')
    parser.add_argument('--port', type=int)
    parser.add_argument('--host')
    parser.add_argument('--https', action='store_true')
    parser.add_argument('--self-test', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.self_test:
        try: self_test(args.self_test)
        except BaseException:
            import traceback
            args.self_test.write_text(traceback.format_exc(), encoding='utf-8')
            raise
        return
    import tkinter as tk
    from tkinter import messagebox, ttk
    if sys.platform != 'win32':
        raise RuntimeError('The tray launcher requires Windows.')
    root = tk.Tk()
    root.withdraw()
    root.title('CouchPad')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    mutex = kernel.CreateMutexW(None, False, 'Local\\CouchPad.Tray')
    if not mutex: raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        messagebox.showinfo('CouchPad is already running', 'Use the CouchPad icon in the system tray (including the hidden icons arrow).')
        kernel.CloseHandle(mutex)
        root.destroy()
        return
    folder = data_directory()
    folder.mkdir(parents=True, exist_ok=True)
    os.chdir(folder)
    log_path = folder / 'couchpad.log'
    handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=2, encoding='utf-8')
    logging.basicConfig(level=logging.INFO, handlers=[handler], format='%(asctime)s %(levelname)s %(message)s', force=True)
    server = worker = backend = media = tray = None
    errors: list[str] = []
    stopping = False
    pair_window = None
    try:
        settings = Settings.load(folder / 'config.json')
        if args.port is not None:
            settings = Settings.model_validate({**settings.model_dump(), 'port': args.port})
        host = args.host or lan_ip()
        token = settings.token or secrets.token_urlsafe(18)
        if args.backend == 'mock': backend = MockBackend()
        else:
            from .gamepad.vgamepad_backend import VGamepadBackend
            backend = VGamepadBackend()
        media = MediaController(args.backend == 'mock', settings.mouse_sensitivity, settings.mouse_acceleration)
        app = create_app(settings, backend, media, token)
        import uvicorn
        options = {}
        if args.https:
            cert, key = certificate(host)
            options.update(ssl_certfile=cert, ssl_keyfile=key)
        server = uvicorn.Server(uvicorn.Config(app, host='0.0.0.0', port=settings.port,
                                log_config=None, access_log=False, ws_max_size=4096,
                                ws='websockets-sansio', timeout_graceful_shutdown=1, **options))
        url = f'{"https" if args.https else "http"}://{host}:{settings.port}/?{urlencode({"t": token})}'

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
            if pair_window is not None and pair_window.winfo_exists():
                pair_window.deiconify()
                pair_window.lift()
                return
            import qrcode
            pair_window = tk.Toplevel(root)
            pair_window.title('CouchPad — Scan to connect')
            pair_window.resizable(False, False)
            frame = ttk.Frame(pair_window, padding=22)
            frame.pack()
            ttk.Label(frame, text='CouchPad', font=('Segoe UI', 22, 'bold')).pack()
            ttk.Label(frame, text=f'{"PREVIEW / NO REAL INPUT" if args.backend == "mock" else "Xbox controller ready"} · Same Wi-Fi → scan → tap Start').pack(pady=8)
            qr = qrcode.QRCode(border=4)
            qr.add_data(url)
            qr.make(fit=True)
            matrix = qr.get_matrix()
            scale = max(3, min(7, 320 // len(matrix)))
            size = len(matrix) * scale
            canvas = tk.Canvas(frame, width=size, height=size, bg='white', highlightthickness=0)
            canvas.pack(pady=10)
            for y, row in enumerate(matrix):
                for x, cell in enumerate(row):
                    if cell: canvas.create_rectangle(x*scale,y*scale,(x+1)*scale,(y+1)*scale,fill='black',outline='')
            address = ttk.Entry(frame, width=62)
            address.insert(0, url)
            address.configure(state='readonly')
            address.pack(pady=8)
            def copy_link() -> None:
                root.clipboard_clear()
                root.clipboard_append(url)
            ttk.Button(frame, text='Copy pairing link', command=copy_link).pack(fill='x', pady=4)
            ttk.Button(frame, text='Hide to tray', command=pair_window.destroy).pack(fill='x', pady=4)
            ttk.Label(frame, text='Close this window and VS Code while gaming.\nRight-click the tray icon → Exit to stop the controller.', justify='center').pack(pady=8)

        def stop() -> None:
            nonlocal stopping
            if stopping: return
            stopping = True
            server.should_exit = True
            if pair_window is not None and pair_window.winfo_exists(): pair_window.destroy()

        def check_server() -> None:
            if not worker.is_alive():
                if not stopping:
                    messagebox.showerror('CouchPad stopped', 'The server could not stay running. Check whether port ' + str(settings.port) + ' is already in use.\n\n' + '\n'.join(errors) + '\n\nLog: ' + str(log_path))
                root.quit()
                return
            root.after(200, check_server)

        from .win_tray import WindowsTray
        tray = WindowsTray(root, [('Show pairing QR', show_pairing),
                                  ('Open controller monitor', lambda: webbrowser.open(url.replace('/?', '/debug?'))),
                                  ('Open log folder', lambda: os.startfile(folder)), ('Exit CouchPad', stop)])
        root.protocol('WM_DELETE_WINDOW', stop)
        root.after(200, check_server)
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
    except Exception as error:
        logging.exception('Desktop startup failed')
        messagebox.showerror('CouchPad could not start', f'{error}\n\nFor the real controller, install ViGEmBus.\nTry --backend mock for a preview.\n\nLog: {log_path}')
    finally:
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

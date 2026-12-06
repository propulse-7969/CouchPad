"""Run with python -m server.main; scan the terminal QR on your phone."""
import argparse
import logging
import sys
from urllib.parse import urlencode
from .app import create_app
from .config import Settings, SettingsError
from .gamepad.mock_backend import MockBackend
from .media import MediaController
from .net import certificate, lan_ip
from .pairing import display, new_code, normalize

def main() -> None:
    """Configure hardware, print pairing details and run the LAN server."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int)
    parser.add_argument('--host', help='LAN IPv4 printed in the QR; server binds all interfaces')
    parser.add_argument('--backend', choices=['mock','vgamepad'], default='vgamepad' if sys.platform == 'win32' else 'mock')
    parser.add_argument('--https', action='store_true')
    parser.add_argument('--verbose', action='store_true')
    parser.add_argument('--allow-takeover', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format='%(levelname)s %(message)s')
    try: settings = Settings.load()
    except SettingsError as error: parser.exit(1, f'{error}\n')
    if args.port is not None: settings = settings.model_copy(update={'port': args.port})
    settings = Settings.model_validate(settings.model_dump())
    settings.allow_takeover |= args.allow_takeover
    token = normalize(settings.token) if settings.token else new_code()
    host = args.host or lan_ip()
    if args.backend == 'vgamepad':
        from .gamepad.vgamepad_backend import VGamepadBackend
        try: backend = VGamepadBackend()
        except Exception as error:
            parser.exit(1, f'Virtual controller unavailable: {error}\nInstall ViGEmBus or preview with --backend mock.\n')
    else: backend = MockBackend()
    media = MediaController(args.backend == 'mock', settings.mouse_sensitivity, settings.mouse_acceleration)
    app = create_app(settings, backend, media, token)
    url = f'{"https" if args.https else "http"}://{host}:{settings.port}/?{urlencode({"t": token})}'
    base = f'{"https" if args.https else "http"}://{host}:{settings.port}'
    print(f'\nCOUCHPAD / {backend.name.upper()}\nSame Wi-Fi. Scan the QR, or open {base} and enter the code.\n'
          f'\n    CODE:  {display(token)}\n\n{url}\n')
    import qrcode
    qr = qrcode.QRCode(border=4)
    qr.add_data(url)
    qr.make(fit=True)
    try: qr.print_ascii(invert=True)
    except UnicodeEncodeError:
        for row in qr.get_matrix(): print(''.join('##' if cell else '  ' for cell in row))
    print('\nAllow Windows Firewall on Private networks only. Ctrl+C stops.\n')
    options = {}
    if args.https:
        cert, key = certificate(host)
        options.update(ssl_certfile=cert, ssl_keyfile=key)
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=settings.port, access_log=False, ws_max_size=4096, **options)

if __name__ == '__main__': main()

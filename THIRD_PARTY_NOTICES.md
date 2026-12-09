# Third-party notices

CouchPad is licensed under the MIT License (see `LICENSE`). The Windows installer and
`CouchPad.exe` also contain the following third-party software, each under its own license.
Full license texts are available from each project's homepage.

## Bundled in the installer

| Component | License | Homepage |
| --- | --- | --- |
| ViGEmBus driver 1.22.0 (Nefarius Software Solutions e.U.) | BSD-3-Clause | https://github.com/nefarius/ViGEmBus |

The installer runs the official, signed ViGEmBus setup only when the driver is missing.
Uninstalling CouchPad leaves the driver installed.

## Bundled in CouchPad.exe

| Component | License | Homepage |
| --- | --- | --- |
| Python 3.14 | PSF License 2.0 | https://www.python.org |
| vgamepad (includes ViGEmClient) | MIT | https://github.com/yannbouteiller/vgamepad |
| pynput | LGPL-3.0 | https://github.com/moses-palmer/pynput |
| FastAPI | MIT | https://github.com/fastapi/fastapi |
| Starlette | BSD-3-Clause | https://github.com/encode/starlette |
| Uvicorn | BSD-3-Clause | https://github.com/encode/uvicorn |
| Pydantic, pydantic-core | MIT | https://github.com/pydantic/pydantic |
| websockets | BSD-3-Clause | https://github.com/python-websockets/websockets |
| h11 | MIT | https://github.com/python-hyper/h11 |
| httptools | MIT | https://github.com/MagicStack/httptools |
| AnyIO | MIT | https://github.com/agronholm/anyio |
| qrcode | BSD | https://github.com/lincolnloop/python-qrcode |
| cryptography | Apache-2.0 OR BSD-3-Clause | https://github.com/pyca/cryptography |
| cffi | MIT-0 | https://github.com/python-cffi/cffi |
| pycparser | BSD-3-Clause | https://github.com/eliben/pycparser |
| idna | BSD-3-Clause | https://github.com/kjd/idna |
| click | BSD-3-Clause | https://github.com/pallets/click |
| colorama | BSD-3-Clause | https://github.com/tartley/colorama |
| python-dotenv | BSD-3-Clause | https://github.com/theskumar/python-dotenv |
| PyYAML | MIT | https://github.com/yaml/pyyaml |
| watchfiles | MIT | https://github.com/samuelcolvin/watchfiles |
| typing-extensions | PSF License 2.0 | https://github.com/python/typing_extensions |
| annotated-types, typing-inspection, annotated-doc | MIT | https://github.com/pydantic |
| six | MIT | https://github.com/benjaminp/six |
| Barlow typeface (Jeremy Tribby), in `static/fonts` | SIL Open Font License 1.1 | https://github.com/jpt/barlow |

**pynput (LGPL-3.0):** CouchPad's complete source code and build scripts are public in this
repository, so anyone can rebuild CouchPad with a modified version of pynput, as the LGPL
requires.

## Build tools (not redistributed)

| Tool | License | Note |
| --- | --- | --- |
| PyInstaller | GPL-2.0 with bootloader exception | The exception allows distributing built apps under any license |
| Inno Setup | Inno Setup License | Free for any use, including commercial |

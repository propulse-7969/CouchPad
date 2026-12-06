# CouchPad

Use your phone as an Xbox controller, media remote, and touchpad for your Windows PC.

Nothing to install on the phone: it connects through its web browser to a small app that runs
in your PC's system tray. Pair with a QR code or a 6-character code, and play from the couch.

- **Gamepad** – a virtual Xbox 360 controller that games see as real (via the ViGEmBus driver), with
  analog sticks and triggers, multi-touch, haptics and rumble.
- **Media remote** – play/pause, seek, volume, tracks, and a swipe pad.
- **Touchpad** – works like a laptop precision touchpad (tap, drag, two-finger scroll, three- and
  four-finger swipes) with zoom buttons and a live keyboard.
- **Keeps itself up to date** from GitHub Releases.

## Download and install

1. Download **CouchPadSetup.exe** from the [latest release](https://github.com/propulse-7969/CouchPad/releases/latest).
2. Run it. CouchPad isn't code-signed, so Windows may say *"Windows protected your PC"*: click
   **More info → Run anyway**.

Requires 64-bit Windows 10 or 11, and a phone with a modern browser (Chrome on Android works best).

The setup installs CouchPad for your Windows user in `%LOCALAPPDATA%\Programs\CouchPad`. Windows
asks for permission **once**, only if something system-wide is needed:

- the **ViGEmBus** driver (bundled; installed only if missing), which lets games see the virtual controller;
- a **Windows Firewall** rule so your phone can connect.

Updates install without any prompt. Uninstall from **Settings → Apps**; the driver stays, as other
apps may use it.

## Connect your phone

The CouchPad window walks you through it:

1. **Turn on Mobile hotspot** on the PC (the window shows whether it's on, with a button to open the setting).
2. **Connect the phone** to that hotspot's Wi-Fi (the window shows its name).
3. **Scan the QR code**, or open `http://192.168.137.1:8765` on the phone and type the 6-character
   code. You can also put the code in the address: `http://192.168.137.1:8765/ABC234`.

Then tap **Start**. The phone remembers the code until CouchPad restarts with a new one.

The hotspot is recommended because many routers stop devices on the same Wi-Fi from reaching each
other. A shared Wi-Fi network also works if yours allows it; the window then shows the PC's Wi-Fi address.

Codes are random each launch, use letters and digits without look-alikes (`0/O`, `1/I`), and ignore
case, spaces and dashes. Five wrong codes from one device lock it out for 30 seconds, doubling each
time up to 15 minutes. Only one phone controls the PC at a time.

## Using CouchPad

### Gamepad

Landscape only. Use separate fingers for sticks, buttons and triggers; slide across face buttons to
switch presses, and the D-pad supports diagonals. Analog triggers start lightly pressed and increase
as you slide down. Check the controller in Windows with `joy.cpl`.

### Media

Controls the PC's current media session and volume: play/pause, seek, volume (hold to repeat), mute,
and tracks. On the swipe pad, tap to play/pause, swipe sideways to seek and up/down for volume.
Seeking sends arrow keys, so keep the video window focused.

### Touchpad

| Gesture | On the PC | Setting |
| --- | --- | --- |
| One finger | Move the pointer | Pointer speed |
| Tap / two-finger tap | Left / right click | Tap to click |
| Tap, then touch again and move | Drag (tap twice to double-click) | Tap and drag |
| Two fingers | Smooth vertical and horizontal scroll | Scroll speed, Natural scrolling |
| Zoom buttons | Zoom out / in (hold to repeat) | – |
| Three fingers ↑ / ↓ | Task View / show desktop | 3-finger swipe |
| Three fingers ← / → | Switch apps or desktops | 3-finger swipe |
| Four fingers | Same, defaulting to desktops | 4-finger swipe |
| Three-finger tap | Windows Search or middle click | 3-finger tap |

With tap-and-drag on, single taps click about 0.2 s late so a second touch can start a drag. Some
phones reserve three-finger swipes for screenshots; turn that off in the phone's settings.

**Keyboard:** click into a text box on the PC, then type in the phone's text field. With
**Live typing** on (the default) every keystroke is sent as you type, including autocorrect,
backspace and paste; Enter, Tab, Esc and the arrows act on the PC directly. With it off, type a
draft and tap **Send**.

### Settings and fullscreen

The phone's **Settings** cover feel (vibration, click sound), sticks, triggers, layout (left-handed,
size, opacity), touchpad and gestures, and live typing. They're saved on the phone. The header button
next to Settings toggles fullscreen (on iPhone, use **Add to Home Screen** instead).

## The tray app

Closing the CouchPad window keeps it running in the system tray; double-click the tray icon to reopen
it. The window shows which phone is connected and for how long, with a **Disconnect** button. A
disconnected phone stays off until someone taps **Reconnect**, and can't reconnect for 15 seconds.

Right-click the tray icon for **Disconnect phone**, **Check for updates**, the controller monitor, the
log folder, and **Exit CouchPad**. Exiting releases the controller. Settings and logs live in
`%LOCALAPPDATA%\CouchPad`.

## Updates

CouchPad checks GitHub shortly after it starts and every 6 hours. A newer version is downloaded and
verified (size and SHA-256) before it can run, then a notification and a banner in the window
announce it, with **What's new** and **Update now**. Otherwise it installs by itself once no phone has
been connected and the window has been closed for a minute, and reopens on the new version.
Pre-releases are never offered.

## Configuration

Optional, in `%LOCALAPPDATA%\CouchPad\config.json`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `port` | `8765` | Port the phone connects to |
| `token` | random | A fixed 6-character pairing code instead of a new one each launch |
| `auto_update` | `true` | Install updates by themselves when idle (required updates always do) |
| `deadzone` | `0.08` | Stick deadzone (0–1) |
| `timeout` | `0.5` | Seconds without input before all controls are released |
| `mouse_sensitivity` | `1` | Pointer speed multiplier on the PC |
| `mouse_acceleration` | `0.01` | Pointer acceleration |
| `allow_takeover` | `false` | Let a second phone take over instead of being refused |

Unknown settings are ignored. Anyone with the code and network access can control the PC, so use
CouchPad on networks you trust and never forward its port on your router.

## Troubleshooting

- **The phone can't connect:** use the PC's Mobile hotspot (routers with guest mode or client
  isolation block phone-to-PC traffic). A phone on mobile data can't reach the PC.
- **No controller in games:** make sure the ViGEmBus driver installed (run the setup again), restart
  if asked, and check `joy.cpl`. Turn off Steam Input for the game if it sees double input.
- **Lag:** keep the phone close to the PC, turn off battery saver, and keep the screen on.
  The phone shows the round-trip time in its header.
- **Vibration:** depends on the phone and browser; iPhone browsers don't support web vibration.
- **Logs:** tray menu → **Open log folder**.

## Building from source

Requires Windows 10/11 and Python 3.11+ (CI uses 3.14).

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m server.main --backend mock
```

`server.main` runs the server in a terminal and prints the QR code and pairing code. `--backend mock`
previews everything without injecting any input; without it, the real controller needs the ViGEmBus
driver. Other options: `--port`, `--host` (address to advertise), `--https` (self-signed certificate),
`--allow-takeover`, `--verbose`.

Installing `vgamepad` launches its own (older) ViGEmBus installer if the driver is missing; set
`VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` to skip it, for example on build machines.

**Tests:**

```powershell
python -m pytest -q
python tests/smoke_server.py   # needs Node.js: checks the JavaScript and real HTTP/WebSocket traffic
```

**Packaging:**

```powershell
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\build_exe.ps1     # dist\CouchPad.exe (PyInstaller, single file)
.\build_setup.ps1   # dist\CouchPadSetup.exe (needs Inno Setup 6.7+ and the ViGEmBus setup)
```

`build_setup.ps1` needs [Inno Setup](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`)
and `ViGEmBus_1.22.0_x64_x86_arm64.exe` from the [ViGEmBus releases](https://github.com/nefarius/ViGEmBus/releases)
in the project folder; it refuses a driver installer that isn't validly signed by Nefarius Software
Solutions. `CouchPad.exe --self-test <report.json>` checks a packaged build without injecting input.

## Releasing

The version lives in `server/__init__.py`.

```powershell
python tools/bump.py patch      # or minor / major / 1.2.0-beta.1
git commit -am "Release v1.0.1"
git tag v1.0.1
git push origin main v1.0.1
```

The tag triggers `.github/workflows/release.yml`, which checks the tag matches the code, runs the
tests, builds and self-tests the setup (ViGEmBus and Inno Setup are downloaded and pinned by
checksum), and publishes a GitHub Release with `CouchPadSetup.exe`, its `.sha256`, and the
`latest.json` that installed copies update from. Suffixed versions such as `1.2.0-beta.1` become
pre-releases. Running the workflow by hand from the Actions tab is a dry run that publishes nothing.
`.github/workflows/ci.yml` tests and builds every push and pull request.

Raise `MIN_SUPPORTED` in `server/version.py` to make older installs update even with auto-update off.

## How it works

The tray app (`server/desktop.py`) runs a FastAPI server and serves the phone UI (`static/`). The
phone sends JSON over a WebSocket; the server validates every message (`server/protocol.py`) and
drives the virtual pad through ViGEmBus (`vgamepad`) or the mouse and keyboard through `pynput`.
All inputs are released after 500 ms without messages, when the phone hides the page, on
disconnect, and on exit.

<details>
<summary>WebSocket protocol</summary>

Connect to `/ws?t=<code>`. Close codes: 4401 wrong code, 4429 locked out, 4409 another phone is
connected, 4410 taken over, 4411 disconnected from the PC. `POST /api/pair` with `{"code": "…"}`
checks a code first (200, 401, 403 during the reconnect cooldown, or 429). Messages are JSON objects
of at most 4096 bytes:

| Message | Fields |
| --- | --- |
| `hello` | `v:1`, `client` (up to 256 characters) |
| `btn` | `id:A/B/X/Y/LB/RB/VIEW/MENU/GUIDE/LS/RS/DU/DD/DL/DR`, `d:0/1` |
| `stick` | `id:L/R`, `x,y` in [-1,1], positive Y up |
| `trig` | `id:LT/RT`, `v` in [0,1] |
| `state` | `buttons:[]`, `L:[x,y]`, `R:[x,y]`, `LT`, `RT`; omitted controls reset |
| `media` | `a:play_pause/next/prev/vol_up/vol_down/mute/seek_back/seek_forward` |
| `text` | `text`: 1–512 characters, no control characters |
| `key` | `key:enter/backspace/tab/escape/space/left/right/up/down` |
| `mouse` | `dx,dy` in [-1000,1000] |
| `click` | `b:left/right/middle`, `d:0/1` |
| `scroll` | `dx,dy` wheel notches in [-100,100]; fractions scroll smoothly |
| `zoom` | `steps`: integer in [-20,20] (Ctrl + wheel) |
| `gesture` | `g:task_view/show_desktop/app_next/app_prev/desktop_next/desktop_prev/search` |
| `ping` | `ts`, echoed in `pong` (the client sends one every 150 ms) |
| `blur` | releases all controls |

The server sends `welcome`, `pong`, `rumble` (`l,s` in 0–1), `player`, and `error` (`msg`).

</details>

## License

CouchPad is released under the [MIT License](LICENSE). It bundles third-party software, including
the ViGEmBus driver; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

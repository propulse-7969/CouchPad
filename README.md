# CouchPad

Turn your phone into an Xbox 360 controller, media remote, and touchpad for your Windows laptop. Nothing to install on the phone: it connects through its browser over the laptop's Mobile hotspot (or a local Wi-Fi network), pairs with a QR code or a 6-character code, and is served by a small FastAPI/WebSocket server that runs from the system tray.

## Install and run

### Windows tray executable

Double-click `dist\CouchPad.exe` after building. It starts the server and shows a pairing window with a QR code and a 6-character code. Scan it or type the code (see Pairing), then close that window to leave CouchPad running in the system tray. VS Code and PowerShell can both be closed. The window shows whether a phone is connected (device, address and for how long) with a **Disconnect** button; a disconnected phone stays off until someone taps **Reconnect** on it, and for 15 seconds the laptop refuses it anyway (so even an out-of-date page can't bounce straight back); the window shows the countdown. Double-click the tray icon to reopen the window; hover it for the connection status; right-click for **Disconnect phone**, the controller monitor, the log folder, or **Exit CouchPad**. Exit stops the server and releases the controller. If the icon is hidden, open Windows' tray overflow arrow. Only one tray instance runs per Windows login session.

The executable bundles Python, web assets, and application packages. ViGEmBus is still a separate Windows driver requirement; install it once using the regular setup below. No administrator privileges are needed to run CouchPad after driver installation. The tray launcher uses Windows' native notification APIs and Python's built-in Tk UI. The executable, tray, and pairing window use the web app's couch logo (`static/couchpad.ico`, regenerated with `python tools/make_icon.py`).

Settings, certificates, and rotating logs live in `%LOCALAPPDATA%\CouchPad`, so the executable can be moved without losing configuration. The tray app reads its `config.json` there, separately from the development CLI's project-local configuration. Defaults create a fresh 6-character pairing code each launch, shown in large type in the pairing window. Phone disconnects during startup/shutdown are expected.

Build on Windows with PyInstaller (a build-only dependency):

```powershell
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\build_exe.ps1
```

Output is a single `dist\CouchPad.exe` built with PyInstaller's windowless option. The build script and `.spec` are reproducible locally. The executable still runs the Python server; packaging removes the need to keep the editor or a console open. Startup takes a few seconds while the single-file bundle extracts. It is unsigned, so Windows may display an unknown-publisher warning.

### Setup installer (for sharing)

`dist\CouchPadSetup.exe` installs CouchPad **per user** in `%LOCALAPPDATA%\Programs\CouchPad`
(Start-menu entry, uninstaller, MIT license page) without administrator rights. One Windows
permission prompt appears only when something system-wide is needed: installing the ViGEmBus
driver if it is missing, adding the firewall rule (private and public networks, since phones
on the laptop's hotspot arrive on a public-profile network), or removing an old all-users
install. It offers a restart if the driver needs one.

Updates reuse the same file silently: `CouchPadSetup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART`
waits up to 30 s for CouchPad to exit, replaces it, and relaunches it with `--updated`.
Add `/LOG="path"` to record what it did.

```powershell
winget install JRSoftware.InnoSetup          # once
# put ViGEmBus_1.22.0_x64_x86_arm64.exe (github.com/nefarius/ViGEmBus/releases) in this folder
.\build_setup.ps1
```

The build refuses a driver installer that is not validly signed by Nefarius Software
Solutions, and builds the app into `build\stage` so it works while CouchPad is running.

Optional launch arguments from a shortcut's Target field:

```text
"C:\path\to\CouchPad.exe" --backend mock
"C:\path\to\CouchPad.exe" --port 9000 --host 192.168.1.25
"C:\path\to\CouchPad.exe" --https
```

Packaged diagnostic (creates then removes a hidden native tray icon; no virtual controller or input injection): `CouchPad.exe --self-test <absolute-report-path>`. It checks bundled assets, native tray callbacks/lifecycle, Tk, Windows backend imports, real loopback HTTP/WebSocket input, and neutral shutdown.

Use Python 3.11+ on Windows 10/11. From this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m server.main
```

The Windows `vgamepad` installation offers a ViGEmBus driver installer; complete it and restart Windows if asked. The driver is required for a virtual controller. See [vgamepad's installation instructions and API](https://github.com/yannbouteiller/vgamepad). Allow Python through Windows Firewall when Windows asks. Keep the terminal running, connect your phone to the laptop's Mobile hotspot (or the same Wi-Fi), scan the QR or enter the code, and tap Start. No phone app, account, frontend build, or Internet connection is needed during use.

```powershell
python -m server.main --backend mock
python -m server.main --port 9000 --host 192.168.1.25
python -m server.main --https
python -m server.main --allow-takeover --verbose
```

Mock mode previews every mode without injecting gamepad, keyboard, or mouse input. Non-Windows systems default to mock. `--host` overrides the advertised LAN IPv4 address; listening remains on `0.0.0.0`. The automatic route may select a VPN/virtual adapter, so use the override when necessary. `--verbose` logs validated events; HTTP access logging is disabled to avoid printing pairing tokens.

HTTPS creates an IP-specific certificate and key in `certs/` on first run. Your phone will show a certificate warning; accept it for this trusted local server. A self-signed certificate may still need to be trusted by the phone OS before secure-context APIs work. Wake Lock and orientation/fullscreen remain browser-dependent; HTTP is the default. Regenerate expired certificates by deleting the corresponding files while the server is stopped.

## Play and verify

Open `joy.cpl` on Windows: an Xbox 360 controller should appear while the real backend runs. Test its Properties panel before launching a game. Phone Settings → Controller monitor shows authenticated live inputs without occupying the controller connection. You can also open the laptop's printed URL, then replace `/` with `/debug`, preserving `?t=...`.

Move, aim, press face buttons, and pull triggers with separate fingers. Sliding across face buttons transfers the press; the D-pad supports diagonals. Analog triggers start lightly pressed and increase as you slide down. Settings include digital triggers, floating/fixed sticks, deadzone, exponential response, L3/R3 double-tap, mirrored layout, size, opacity, sound, haptics, touch sensitivity, and touch markers. Defaults use dedicated L3/R3 buttons and a floating left stick.

Media buttons control the laptop's active playback session/system volume using [pynput media keys](https://pynput.readthedocs.io/en/latest/keyboard.html). Hold volume buttons to repeat. Touchpad mode works like a Windows precision touchpad (see Touchpad gestures below). Commands affect the Windows desktop; they do not report playback status.

The server neutralizes gamepad and held mouse buttons after 500 ms without valid messages, on blur/backgrounding, on disconnect, on takeover, and on shutdown. The visible client sends a heartbeat every 150 ms; a full state snapshot every second repairs drift. Only one phone controls the pad by default. A second phone gets a clear rejection; `--allow-takeover` releases the previous client's inputs before transferring ownership.

## Configuration

Optional `config.json` (ignored by Git):

```json
{"port":8765,"deadzone":0.08,"timeout":0.5,"mouse_sensitivity":1,"mouse_acceleration":0.01,"allow_takeover":false,"auto_update":true}
```

Add `"token":"HOME42"` (exactly 6 letters/digits) to keep the same pairing code across restarts; otherwise a new code is generated each launch. Anyone with the code and network access can control the laptop. Use on a trusted LAN, with no router port forwarding. The monitor uses the same code.

## Protocol v1

Connect to `/ws?t=<code>`; wrong codes close with 4401, locked-out devices with 4429, busy controllers with 4409, replaced controllers with 4410, and phones disconnected from the laptop with 4411. `POST /api/pair` with `{"code": "..."}` checks a code first (200, 401, or 429 with `Retry-After`). Send JSON objects (maximum 4096 bytes):

| Message | Fields |
| --- | --- |
| `hello` | `v:1`, `client` (up to 256 characters) |
| `btn` | `id:A/B/X/Y/LB/RB/VIEW/MENU/GUIDE/LS/RS/DU/DD/DL/DR`, `d:0/1` |
| `stick` | `id:L/R`, `x,y` in [-1,1], positive Y up |
| `trig` | `id:LT/RT`, `v` in [0,1] |
| `state` | `buttons:[]`, `L:[x,y]`, `R:[x,y]`, `LT`, `RT`; omitted controls reset |
| `media` | `a:play_pause/next/prev/vol_up/vol_down/mute/seek_back/seek_forward` |
| `text` | `text`: 1–512 characters, no control characters; typed as-is |
| `key` | `key:enter/backspace/tab/escape/space/left/right/up/down`; tapped once |
| `mouse` | `dx,dy` in [-1000,1000] |
| `click` | `b:left/right/middle`, `d:0/1` |
| `scroll` | `dx`, `dy` wheel notches in [-100,100] (fractions scroll smoothly; positive = right/up) |
| `zoom` | `steps`: integer in [-20,20]; Ctrl + wheel, positive zooms in |
| `gesture` | `g:task_view/show_desktop/app_next/app_prev/desktop_next/desktop_prev/search`; the server owns the key combinations |
| `ping` | `ts`: finite client timestamp, echoed in `pong` |
| `blur` | no additional fields; neutralizes all controls |

Server messages: `welcome` (`backend`, `version:1`), `pong` (`ts`), `rumble` (`l,s` normalized 0–1), `player` (`n`, raw driver LED code), and `error` (`msg`). Invalid messages return an error without refreshing the heartbeat lease. Buttons send immediately; analog input coalesces by control per animation frame, with a 0.01 change threshold. Backend snapshots commit once per message. Rumble crosses the driver's callback thread via the event loop, throttles nonzero notifications to 20 Hz, and always queues stops.

## Troubleshooting and limits

- Can't connect: use the laptop's Mobile hotspot (see Pairing); on a shared Wi-Fi, routers with guest mode or AP/client isolation block phone-to-laptop traffic. Also check the Windows Firewall rule, VPN routing, and that both devices are on the same network. Try `--host` with the Wi-Fi or laptop hotspot address. A phone using mobile data cannot reach the LAN server.
- No virtual controller: finish ViGEmBus installation, reboot if required, and check `joy.cpl`. Hardware initialization failures report an error; mock mode remains available. Disable duplicate Steam Input mappings if a game sees double input.
- High latency: use a good 5 GHz connection, stay near the access point, disable battery saver, and keep the screen awake. RTT is displayed; the 30 ms target requires testing on your own network.
- Android vibration depends on browser/device permissions. Rumble uses 40 ms vibration pulses; this is an approximation of intensity. iOS Safari has no standard web vibration. The switch/label fallback is attempted for press ticks only, and may produce no haptic on a given iOS version. Audio and visual feedback remain available. Rumble fidelity and rapid repeat haptics require device testing.
- iPhone: use Add to Home Screen where available for full screen. Gamepad mode shows a rotate prompt in portrait; Media and Touchpad work either way. No service worker/offline mode is included because control always needs the laptop.
- Linux uinput is not implemented; use mock mode there. Web Audio reuses a generated buffer but allocates short-lived source nodes per press because Web Audio sources are single-use.

## Updates

Installed copies keep themselves current from GitHub Releases. CouchPad checks
`releases/latest/download/latest.json` shortly after it starts and every 6 hours, downloads a newer
setup to `%LOCALAPPDATA%\CouchPad\updates`, and verifies its size and SHA-256 before it can run.
A Windows notification and a banner in the CouchPad window say it is ready (**Update now**,
**What's new**). With `"auto_update": true` (the default) it installs by itself once no phone has
been connected and the window has been closed for a minute; required updates (below the release's
`min_supported`) do so even with auto-update off. Installing runs the setup silently, which replaces
CouchPad and reopens it with an "Updated to x.y.z" banner. Pre-releases are never offered.
Tray menu → **Check for updates** checks immediately and reports the result.

## Releasing

The version lives in one place, `server/__init__.py`. To release:

```powershell
python tools/bump.py patch      # or minor / major / 1.2.0-beta.1
git commit -am "Release v1.0.1"
git tag v1.0.1
git push origin main v1.0.1
```

Pushing the tag runs `.github/workflows/release.yml` on GitHub Actions: it checks the tag
matches the code, runs the tests, builds `CouchPadSetup.exe` (downloading ViGEmBus and Inno
Setup pinned by checksum), self-tests the packaged app, and publishes a GitHub Release with
`CouchPadSetup.exe`, its `.sha256`, and `latest.json` for the in-app updater. Versions with a
suffix such as `1.2.0-beta.1` are published as pre-releases. Run the workflow by hand from the
Actions tab for a dry run that builds everything without publishing.

`build_exe.ps1` writes the version into `CouchPad.exe` (Properties → Details) and
`build_setup.ps1` into the installer. `.github/workflows/ci.yml` tests and builds every push.

## Development

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m compileall -q server
```

With Node.js already installed, `python tests/smoke_server.py` additionally checks all JavaScript modules and runs real HTTP/WebSocket traffic against a temporary loopback mock server. Node is optional development tooling, not an application dependency.

Tests cover invalid messages, radial deadzone/rescaling, one-update backend mapping, rumble normalization, fake-clock heartbeat timeouts, snapshots, real ASGI WebSocket authentication/exclusivity, invalid-message recovery, and disconnect neutralization. No hardware is needed. Phone multitouch, browser console behavior, actual media keys, ViGEmBus, game rumble, LAN latency, and platform-specific haptics need manual verification on the target devices.

## Media remote

The Media tab includes play/pause, seek back/forward, volume, mute, track controls,
and a gesture pad: tap to play/pause, swipe horizontally to seek, or vertically
for volume. Arrow keys and Space/Enter also work on the focused gesture pad.
Seeking sends arrow keys to the foreground application; keep your video focused.
The streaming service determines the seek distance. Feedback confirms command
sending, not the actual playback state. Sound and haptics use CouchPad settings.

## Pairing

**Recommended: use the laptop's Mobile hotspot.** Many routers (and guest networks) stop
devices on the same Wi-Fi from reaching each other; the laptop's own hotspot always works.
The CouchPad window walks through it:

1. Turn on **Mobile hotspot** on the laptop (the window shows On/Off live and has an
   **Open hotspot settings** button).
2. Connect the Android phone to that hotspot (the window shows its Wi-Fi name and how
   many devices have joined).
3. Scan the QR code, or open the address and enter the code. While the hotspot is on, the
   address is always `http://192.168.137.1:8765`, so it is easy to remember.

Each launch shows a 6-character code (uppercase letters and digits; `0/O` and `1/I`
are left out so it can't be misread) in the pairing window and the terminal. Connect
the phone any of three ways:

1. Scan the QR code, then tap **Start** (the code is filled in for you).
2. Open the laptop's address, e.g. `http://192.168.137.1:8765`, type the code, tap **Start**.
3. Put the code straight in the address: `http://192.168.137.1:8765/ABC234`.

Codes are not case-sensitive, and spaces or dashes are ignored. The phone remembers the
code, so reopening the page later only needs **Start**; if CouchPad was restarted, the
phone asks for the new code. Five wrong codes from one device lock it out for 30 s,
doubling each time up to 15 minutes, so the code can't be guessed over the network.
Other devices are unaffected. Tray menu → **Open CouchPad** brings the window back.

## Touchpad gestures

| Gesture | Laptop action | Setting (Settings → Touchpad / Gestures) |
| --- | --- | --- |
| One finger | Move the pointer | Pointer speed |
| Tap / two-finger tap | Left / right click | Tap to click |
| Tap, then touch again and move | Click-and-drag (lift to drop); tap twice to double-click | Tap and drag |
| Two fingers | Smooth vertical and horizontal scroll | Scroll speed, Natural scrolling |
| Zoom buttons below the trackpad | Zoom out / in (Ctrl + wheel); hold to repeat | — |
| Three fingers ↑ / ↓ | Task View / show desktop | 3-finger swipe |
| Three fingers ← / → | Switch apps (Alt+Tab) or desktops | 3-finger swipe: Apps, Desktops or Off |
| Four fingers | Same, defaulting to virtual desktops | 4-finger swipe |
| Three-finger tap | Windows Search or middle click | 3-finger tap |

With Tap and drag on, a single tap clicks about 0.2 s late; that pause is what lets a
second touch start a drag. Some Android phones reserve three-finger swipes (for
example, for screenshots); turn that off in the phone's settings if a swipe is swallowed.

## Touchpad keyboard, fullscreen and orientation

Gamepad requires landscape; its rotate prompt leaves the tab buttons accessible.
Media and Touchpad support portrait and landscape. Selecting either unlocks screen
orientation on supported browsers. If a browser cannot lock orientation, the
Gamepad rotate prompt enforces landscape instead.

The header's fullscreen button (left of Settings) enters and leaves fullscreen in
every mode. It is hidden on browsers without the Fullscreen API, such as iPhone
Safari; use Add to Home Screen there.

In Touchpad, click into the target text field on your laptop, then type in the
phone text field. With **Settings → Touchpad → Live typing** on (the default),
every keystroke is sent as you type: the laptop is kept in step with the phone
field, so autocorrect, backspace, paste and keyboard composition all land
correctly. Kana/hangul-style IMEs are sent when you commit a candidate. Enter,
Tab, Escape and the arrows act on the laptop directly and start a fresh line in
the phone field; Backspace in an empty field still deletes on the laptop.
**Clear** empties only the phone field. With Live typing off, type a draft and
tap **Send** (or Enter); nothing is pressed after the text, and a disconnected
attempt keeps your draft.
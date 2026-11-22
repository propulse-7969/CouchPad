# CouchPad

Turn your phone into an Xbox 360 controller, media remote, and touchpad over local Wi-Fi. Inspired by `G:\RemoteTrials`: terminal QR pairing, no phone install, charcoal/lavender styling, simple media buttons, and optional feedback. This project uses the FastAPI/WebSocket stack from the CouchPad brief. It does not reuse RemoteTrials' hardcoded master PIN or its video playback feature.

## Install and run

### Windows tray executable

Double-click `dist\CouchPad.exe` after building. It starts the server and shows a pairing QR window. Scan it, then close that window to leave CouchPad running in the system tray. VS Code and PowerShell can both be closed. Double-click the tray icon to reopen pairing; right-click for the controller monitor, log folder, or **Exit CouchPad**. Exit stops the server and releases the controller. If the icon is hidden, open Windows' tray overflow arrow. Only one tray instance runs per Windows login session.

The executable bundles Python, web assets, and application packages. ViGEmBus is still a separate Windows driver requirement; install it once using the regular setup below. No administrator privileges are needed to run CouchPad after driver installation. The tray launcher uses Windows' native notification APIs and Python's built-in Tk UI. It uses a standard application tray icon.

Settings, certificates, and rotating logs live in `%LOCALAPPDATA%\CouchPad`, so the executable can be moved without losing configuration. The tray app reads its `config.json` there, separately from the development CLI's project-local configuration. Defaults create a fresh pairing token each launch. Phone disconnects during startup/shutdown are expected.

Build on Windows using the approved build-only dependency, PyInstaller:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-build.txt
.\build_exe.ps1
```

Output is a single `dist\CouchPad.exe` built with PyInstaller's windowless option. The build script and `.spec` are reproducible locally. The executable still runs the Python server; packaging removes the need to keep the editor or a console open. Startup takes a few seconds while the single-file bundle extracts. It is unsigned, so Windows may display an unknown-publisher warning.

Optional launch arguments from a shortcut's Target field:

```text
"G:\remoteController\dist\CouchPad.exe" --backend mock
"G:\remoteController\dist\CouchPad.exe" --port 9000 --host 192.168.1.25
"G:\remoteController\dist\CouchPad.exe" --https
```

Packaged diagnostic (creates then removes a hidden native tray icon; no virtual controller or input injection): `CouchPad.exe --self-test <absolute-report-path>`. It checks bundled assets, native tray callbacks/lifecycle, Tk, Windows backend imports, real loopback HTTP/WebSocket input, and neutral shutdown.

Use Python 3.11+ on Windows 10/11. From this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m server.main
```

The Windows `vgamepad` installation offers a ViGEmBus driver installer; complete it and restart Windows if asked. The driver is required for a virtual controller. See [vgamepad's installation instructions and API](https://github.com/yannbouteiller/vgamepad). Allow Python through Windows Firewall on **Private networks only**. Keep the terminal running, connect your phone to the same Wi-Fi, scan the QR, and tap Start. No phone app, account, frontend build, or Internet connection is needed during use.

```powershell
python -m server.main --backend mock
python -m server.main --port 9000 --host 192.168.1.25
python -m server.main --https
python -m server.main --allow-takeover --verbose
```

Mock mode previews every mode without injecting gamepad, keyboard, or mouse input. Non-Windows systems default to mock. `--host` overrides the advertised LAN IPv4 address; listening remains on `0.0.0.0`. The automatic route may select a VPN/virtual adapter, so use the override when necessary. `--verbose` logs validated events; HTTP access logging is disabled to avoid printing pairing tokens.

HTTPS creates an IP-specific certificate and key in `certs/` on first run. Your phone will show a certificate warning; accept it for this trusted local server. A self-signed certificate may still need to be trusted by the phone OS before secure-context APIs work. Wake Lock and orientation/fullscreen remain browser-dependent; HTTP is the default. Regenerate expired certificates by deleting the corresponding files while the server is stopped.

## Play and verify

Open `joy.cpl` on Windows: an Xbox 360 controller should appear while the real backend runs. Test its Properties panel before launching a game. Phone Settings → Open controller monitor shows authenticated live inputs without occupying the controller connection. You can also open the laptop's printed URL, then replace `/` with `/debug`, preserving `?t=...`.

Move, aim, press face buttons, and pull triggers with separate fingers. Sliding across face buttons transfers the press; the D-pad supports diagonals. Analog triggers start lightly pressed and increase as you slide down. Settings include digital triggers, floating/fixed sticks, deadzone, exponential response, L3/R3 double-tap, mirrored layout, size, opacity, sound, haptics, touch sensitivity, and touch markers. Defaults use dedicated L3/R3 buttons and a floating left stick.

Media buttons control the laptop's active playback session/system volume using [pynput media keys](https://pynput.readthedocs.io/en/latest/keyboard.html). Hold volume buttons to repeat. Touchpad mode supports relative movement, tap for left click, two-finger tap for right click, and two-finger scrolling. Commands affect the Windows desktop; they do not report playback status.

The server neutralizes gamepad and held mouse buttons after 500 ms without valid messages, on blur/backgrounding, on disconnect, on takeover, and on shutdown. The visible client sends a heartbeat every 150 ms; a full state snapshot every second repairs drift. Only one phone controls the pad by default. A second phone gets a clear rejection; `--allow-takeover` releases the previous client's inputs before transferring ownership.

## Configuration

Optional `config.json` (ignored by Git):

```json
{"port":8765,"deadzone":0.08,"timeout":0.5,"mouse_sensitivity":1,"mouse_acceleration":0.01,"allow_takeover":false}
```

Add `"token":"a-long-private-random-value"` to persist pairing across restarts; otherwise a new random token is generated each launch. Anyone with that token and network access can control the laptop. Use on a trusted LAN, with no router port forwarding. Token URLs are removed from the phone address bar and saved in tab session storage, following RemoteTrials' pairing approach; the brief's `?t=` URL is retained for QR compatibility. The monitor uses the same token.

## Protocol v1

Connect to `/ws?t=<token>`; invalid tokens close with 4401, busy controllers with 4409, and replaced controllers with 4410. Send JSON objects (maximum 4096 bytes):

| Message | Fields |
| --- | --- |
| `hello` | `v:1`, `client` (up to 256 characters) |
| `btn` | `id:A/B/X/Y/LB/RB/VIEW/MENU/GUIDE/LS/RS/DU/DD/DL/DR`, `d:0/1` |
| `stick` | `id:L/R`, `x,y` in [-1,1], positive Y up |
| `trig` | `id:LT/RT`, `v` in [0,1] |
| `state` | `buttons:[]`, `L:[x,y]`, `R:[x,y]`, `LT`, `RT`; omitted controls reset |
| `media` | `a:play_pause/next/prev/vol_up/vol_down/mute` |
| `mouse` | `dx,dy` in [-1000,1000] |
| `click` | `b:left/right`, `d:0/1` |
| `scroll` | `dy` in [-100,100] |
| `ping` | `ts`: finite client timestamp, echoed in `pong` |
| `blur` | no additional fields; neutralizes all controls |

Server messages: `welcome` (`backend`, `version:1`), `pong` (`ts`), `rumble` (`l,s` normalized 0–1), `player` (`n`, raw driver LED code), and `error` (`msg`). Invalid messages return an error without refreshing the heartbeat lease. Buttons send immediately; analog input coalesces by control per animation frame, with a 0.01 change threshold. Backend snapshots commit once per message. Rumble crosses the driver's callback thread via the event loop, throttles nonzero notifications to 20 Hz, and always queues stops.

## Troubleshooting and limits

- Can't connect: check Private-network firewall rules, the printed IP, guest Wi-Fi/AP isolation, VPN routing, and that both devices share a LAN. Try `--host` with the Wi-Fi or laptop hotspot address. A phone using mobile data cannot reach the LAN server.
- No virtual controller: finish ViGEmBus installation, reboot if required, and check `joy.cpl`. Hardware initialization failures report an error; mock mode remains available. Disable duplicate Steam Input mappings if a game sees double input.
- High latency: use a good 5 GHz connection, stay near the access point, disable battery saver, and keep the screen awake. RTT is displayed; the 30 ms target requires testing on your own network.
- Android vibration depends on browser/device permissions. Rumble uses 40 ms vibration pulses; this is an approximation of intensity. iOS Safari has no standard web vibration. The switch/label fallback is attempted for press ticks only, and may produce no haptic on a given iOS version. Audio and visual feedback remain available. Rumble fidelity and rapid repeat haptics require device testing.
- iPhone: use Add to Home Screen where available. The manifest requests fullscreen/landscape, but browsers can ignore those requests. Portrait shows a rotate prompt. No service worker/offline mode is included because control always needs the laptop.
- Linux uinput is a TODO; use mock. No additional direct dependencies beyond those in the brief were added. Web Audio reuses a generated buffer but allocates short-lived source nodes per press because Web Audio sources are single-use.
- Delivery history consolidates the requested eight milestones into an implementation commit and a verification/documentation commit; the mock application is runnable at both commits.

## Development

```powershell
python -m pytest -q
python -m compileall -q server
```

With Node.js already installed, `python tests/smoke_server.py` additionally checks all JavaScript modules and runs real HTTP/WebSocket traffic against a temporary loopback mock server. Node is optional development tooling, not an application dependency.

Tests cover invalid messages, radial deadzone/rescaling, one-update backend mapping, rumble normalization, fake-clock heartbeat timeouts, snapshots, real ASGI WebSocket authentication/exclusivity, invalid-message recovery, and disconnect neutralization. No hardware is needed. Phone multitouch, browser console behavior, actual media keys, ViGEmBus, game rumble, LAN latency, and platform-specific haptics need manual verification on the target devices.

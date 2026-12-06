# CouchPad

**Turn your phone into a game controller, media remote, and touchpad for your Windows PC.
Free, no app to install, and fast enough to game on.**

[**⬇ Download the latest version**](https://github.com/propulse-7969/CouchPad/releases/latest)

---

## Why CouchPad?

**Most PC remotes cost money and go through the internet.** Many remote-control apps for PC are
paid, need an app on your phone, and send every button press through the internet or a relay
server before it reaches your PC. That round trip is where the lag comes from, and lag is the one
thing a controller can't have.

**CouchPad fixes latency where it starts: the connection.** You never use a controller from far
away from your PC. You're on the couch, in the same room. So instead of going out to the internet
and back, CouchPad uses the **Mobile hotspot that's already built into Windows**: your phone talks
straight to your PC, with nothing in between.

**Nothing to install on your phone.** No app, no account, no sign-up. Any device with Wi-Fi and a web
browser can be the controller: an Android phone, an iPhone, a tablet.

**Fast enough for real games.** In our testing, CouchPad averages **under 10 ms** round-trip over the
hotspot, in the same range as a wireless console controller. You don't have to take our word for it:
the live latency is shown at the top of the screen while you play.

| | Typical PC remote apps | CouchPad |
| --- | --- | --- |
| Price | Often paid or subscription | **Free and open source** |
| Phone app | Required | **None, just the browser** |
| Connection | Internet or relay server | **Direct, over your PC's own hotspot** |
| Works without internet | Usually not | **Yes** |
| Latency | Depends on your internet | **Under 10 ms average in our tests** |

## What you can do

- 🎮 **Gamepad:** a virtual Xbox controller that your games see as the real thing, with analog sticks,
  analog triggers, multi-touch, vibration, and rumble.
- ⏯ **Media remote:** play/pause, seek, volume, tracks, and a swipe pad for lazy nights.
- 🖱 **Touchpad and keyboard:** works like a laptop touchpad (tap, drag, two-finger scroll, three- and
  four-finger swipes, zoom), with a keyboard that types on your PC as you type on your phone.

## Get started

### 1. Install on your PC

1. Download **CouchPadSetup.exe** from the [latest release](https://github.com/propulse-7969/CouchPad/releases/latest).
2. Run it. Windows may say *"Windows protected your PC"* because CouchPad is a free project without a
   paid code-signing certificate: click **More info → Run anyway**.
3. When Windows asks for permission, click **Yes**. This happens once, to install the controller
   driver and let your phone through the firewall.

You need 64-bit Windows 10 or 11.

### 2. Connect your phone

Open CouchPad. Its window walks you through three steps:

1. **Turn on Mobile hotspot** on your PC. The window has a button that opens the setting for you.
2. **Connect your phone** to that hotspot's Wi-Fi. The window shows its name.
3. **Scan the QR code** with your phone's camera and tap **Start**.

No camera? Open **`http://192.168.137.1:8765`** in your phone's browser and type the 6-character code
shown on your PC.

That's it. Your phone remembers the code, so next time you just tap **Start**.

> **Tip:** On iPhone, use **Share → Add to Home Screen** for a full-screen controller.

## Using CouchPad

Switch between **Gamepad**, **Media**, and **Touchpad** at the top of the screen.

### 🎮 Gamepad

Hold your phone sideways. Use separate fingers for the sticks, buttons, and triggers. You can slide
between face buttons, the D-pad handles diagonals, and the triggers press harder the further you
slide down. Games see a standard Xbox controller, so there's nothing to set up in your games.

### ⏯ Media

Controls whatever is playing on your PC: play/pause, skip back and forward, volume (hold to repeat),
mute, and previous/next track. On the big pad, **tap** to play or pause, **swipe sideways** to skip,
and **swipe up or down** for volume.

### 🖱 Touchpad

| Do this on your phone | It does this on your PC |
| --- | --- |
| Slide one finger | Move the pointer |
| Tap / tap with two fingers | Left click / right click |
| Tap, then touch again and move | Drag (tap twice to double-click) |
| Slide two fingers | Scroll up, down, and sideways |
| Zoom buttons below the pad | Zoom out / in |
| Swipe three fingers up / down | Task View / show desktop |
| Swipe three fingers left / right | Switch apps |
| Swipe four fingers left / right | Switch desktops |
| Tap with three fingers | Windows Search |

**Typing:** click into a text box on your PC, then type in the text field on your phone. Every key
appears on your PC as you type, including autocorrect and backspace. The buttons below it give you
Enter, Tab, Esc, and the arrow keys.

### ⚙ Settings

Tap the settings icon on your phone to adjust vibration and click sounds, stick feel, triggers, a
left-handed layout, button size, pointer and scroll speed, natural scrolling, and gestures. The
button next to it switches to full screen.

## Good to know

- **It lives in your system tray.** Closing the CouchPad window keeps it running; double-click the
  tray icon to bring it back. Right-click the icon to disconnect your phone, check for updates, or
  exit.
- **It updates itself.** When a new version is out, CouchPad downloads and checks it, lets you know,
  and installs it when you're not using it, or straight away if you click **Update now**.
- **Your PC stays yours.** CouchPad works only on your local network and never sends anything to the
  internet (apart from checking GitHub for updates). Each session has a new pairing code, guessing it
  gets a device locked out, and only one phone can control your PC at a time. You can disconnect a
  phone from the CouchPad window at any time.

## Troubleshooting

**My phone can't connect.**
Make sure your phone is connected to your PC's **hotspot**, not your home Wi-Fi or mobile data.
Many home routers block devices from talking to each other, which is exactly why CouchPad uses the
hotspot.

**My game doesn't see the controller.**
Run the setup again to make sure the controller driver is installed, and restart your PC if it asks.
If you use Steam, turn off Steam Input for that game so it doesn't see two controllers.

**It feels laggy.**
Keep your phone in the same room as your PC, turn off battery saver on both, and check the latency
number at the top of your phone's screen.

**Vibration doesn't work.**
This depends on your phone and browser. iPhone browsers don't support vibration for websites.

**Something else?**
Right-click the tray icon → **Open log folder**, and [open an issue](https://github.com/propulse-7969/CouchPad/issues)
with the log attached.

## For developers

CouchPad is a Python app (FastAPI and WebSockets) with a plain HTML/JavaScript phone interface.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m server.main --backend mock   # preview without sending any input
.\.venv\Scripts\python -m pytest -q
```

- **Build:** `.\build_exe.ps1` makes `CouchPad.exe`. `.\build_setup.ps1` makes the installer; it
  needs [Inno Setup](https://jrsoftware.org/isinfo.php) and the [ViGEmBus](https://github.com/nefarius/ViGEmBus/releases)
  setup in the project folder.
- **Release:** `python tools/bump.py patch`, commit, then push a `vX.Y.Z` tag. GitHub Actions builds,
  tests, and publishes the release, and installed copies update from it automatically. Step-by-step
  guide: [docs/RELEASING.md](docs/RELEASING.md).
- Installing the `vgamepad` package launches its own driver installer if the driver is missing; set
  `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` to skip it.

## License

CouchPad is free and open source under the [MIT License](LICENSE). It includes the ViGEmBus driver by
Nefarius and other open-source software; see [Third-party notices](THIRD_PARTY_NOTICES.md).

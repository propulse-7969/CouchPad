"""CouchPad's desktop window, styled like the phone app: the '80s reference-manual look, with clean
pages, ink outlines, a five-colour spectrum band, and keys that invert when pressed. Light or dark
follows Windows' app theme, with a button to switch. It shows how to connect and who is connected."""
import base64
import ctypes
import os
import struct
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path

import webbrowser

from . import __version__
from .hotspot import SETTINGS_URI, hotspot_address, hotspot_status
from .updater import release_notes_url

# The phone app's tokens (static/style.css :root), per theme.
SPECTRUM = ('#e4572e', '#f3a712', '#29a36a', '#2e6fd8', '#8a4fd1')
THEMES = {
    'light': dict(BG='#eeeeea', WELL='#e2e2dc', KEY='#f9f9f6', KEY_HOVER='#ffffff', RULE='#1b1c1f', RULE_SOFT='#c9c9c3',
                  INK='#1b1c1f', INK2='#46484e', INK3='#63656c', PRESS='#1b1c1f', PRESS_INK='#f9f9f6',
                  OK='#1b7c4d', BAD='#b5381a', BAND_OFF='#c9c9c3'),
    'dark': dict(BG='#16171a', WELL='#0e0f11', KEY='#23252a', KEY_HOVER='#2c2f35', RULE='#5d6068', RULE_SOFT='#2c2e33',
                 INK='#ecece6', INK2='#babbb5', INK3='#8f9198', PRESS='#ecece6', PRESS_INK='#16171a',
                 OK='#41c486', BAD='#ff7b55', BAND_OFF='#2c2e33'),
}
QR_LIGHT, QR_DARK = '#ffffff', '#1b1c1f'  # always dark on light, so every phone camera reads it
THEME = 'light'
BG = WELL = KEY = KEY_HOVER = RULE = RULE_SOFT = INK = INK2 = INK3 = PRESS = PRESS_INK = OK = BAD = BAND_OFF = ''
theme_choice: str | None = None  # set by the window's theme button for the rest of this session


def windows_theme() -> str:
    """'dark' when Windows apps are set to dark mode, else 'light'."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            return 'light' if winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] else 'dark'
    except (ImportError, OSError):
        return 'light'


def apply_theme(name: str) -> None:
    global THEME
    THEME = name
    globals().update(THEMES[name])


apply_theme('light')


def rounded(canvas, x1, y1, x2, y2, r, **options):
    """Tk has no rounded rectangle: a smoothed polygon whose doubled points keep the edges straight."""
    points = (x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r, x2, y2 - r,
              x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r,
              x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1)
    return canvas.create_polygon(points, smooth=True, splinesteps=12, **options)


def icon_image(path: Path, size: int):
    """The couch logo from couchpad.ico (its frames are PNGs), at the nearest size not smaller than asked."""
    try:
        data = path.read_bytes()
        frames = []
        for i in range(struct.unpack_from('<H', data, 4)[0]):
            width, _, _, _, _, _, length, offset = struct.unpack_from('<BBBBHHII', data, 6 + 16 * i)
            frames.append((width or 256, data[offset:offset + length]))
        frames.sort(key=lambda frame: frame[0])
        png = next((frame for width, frame in frames if width >= size), frames[-1][1])
        return tk.PhotoImage(data=base64.b64encode(png).decode('ascii'))
    except (OSError, struct.error, IndexError, tk.TclError):
        return None


def themed_title_bar(window) -> None:
    """Windows 10/11: a title bar in the window's own colours. Older systems keep the default."""
    def colorref(hex_colour: str) -> int:  # COLORREF is 0x00BBGGRR
        r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
        return b << 16 | g << 8 | r
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        # DWMWA_USE_IMMERSIVE_DARK_MODE, then caption, border and title text colours.
        for attribute, value in ((20, int(THEME == 'dark')), (35, colorref(BG)), (34, colorref(BG)), (36, colorref(INK))):
            setting = ctypes.c_int(value)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(setting), ctypes.sizeof(setting))
    except (AttributeError, OSError):
        pass


def fit(font: tkfont.Font, text: str, width: float) -> str:
    """The text, cut short with an ellipsis if it would be wider than width pixels in this font."""
    if font.measure(text) <= width:
        return text
    while text and font.measure(text + '…') > width:
        text = text[:-1]
    return text.rstrip(' ·') + '…'


def connected_for(since: float) -> str:
    minutes = int(time.time() - since) // 60
    if minutes < 1: return 'connected just now'
    if minutes < 60: return f'connected for {minutes} min'
    return f'connected for {minutes // 60} h {minutes % 60} min'


class PillButton(tk.Canvas):
    """The phone app's key: an outlined face that inverts to ink while pressed. Primary keys are ink-filled."""

    def __init__(self, master, text, command, width, height, scale, bg, font, primary=False, arm_delay=0.):
        # Ignore activation briefly after appearing, so a button that pops up under the cursor
        # (e.g. the update banner changing) can't be triggered by a click meant for what was there.
        self.armed_at = time.monotonic() + arm_delay
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0,
                         bd=0, takefocus=1, cursor='hand2')
        self.command, self.primary, self.enabled = command, primary, True
        self.hover = self.pressed = self.focused = self.by_mouse = False
        self.stroke = max(2, round(2 * scale))
        inset = self.stroke / 2 + 1
        self.focus_ring = rounded(self, 1, 1, width - 1, height - 1, round(10 * scale), fill='', width=self.stroke)
        self.face = rounded(self, inset + 2, inset + 2, width - inset - 2, height - inset - 2, round(7 * scale),
                            width=self.stroke)
        self.label = self.create_text(width / 2, height / 2, text=text, font=font)
        for event, handler in (('<Enter>', self._enter), ('<Leave>', self._leave), ('<ButtonPress-1>', self._press),
                               ('<ButtonRelease-1>', self._release), ('<Return>', self._key), ('<space>', self._key),
                               ('<FocusIn>', self._focus), ('<FocusOut>', self._focus)):
            self.bind(event, handler)
        self._paint()

    def _paint(self) -> None:
        if not self.enabled:
            face, edge, ink = BG, RULE_SOFT, INK3
        elif self.pressed:
            face, edge, ink = (INK2, INK2, BG) if self.primary else (PRESS, PRESS, PRESS_INK)
        elif self.primary:
            face, edge, ink = INK, INK, BG
        else:
            face, edge, ink = (KEY_HOVER if self.hover else KEY), RULE, INK
        self.itemconfigure(self.face, fill=face, outline=edge)
        self.itemconfigure(self.label, fill=ink)
        self.itemconfigure('glyph-line', fill=ink)
        self.itemconfigure('glyph-ring', outline=ink)
        self.itemconfigure(self.focus_ring, outline=SPECTRUM[3] if self.focused else '')
        self.configure(cursor='hand2' if self.enabled else 'arrow')

    def _sink(self, down: bool) -> None:
        if down != self.pressed:
            self.pressed = down
            self._paint()

    def _enter(self, _): self.hover = True; self._paint()
    def _leave(self, _): self.hover = False; self._sink(False); self._paint()
    def _press(self, _):
        if self.enabled: self.by_mouse = True; self.focus_set(); self._sink(True)
    def _release(self, event):
        was = self.pressed
        self._sink(False)
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        if was and inside and self.enabled and time.monotonic() >= self.armed_at: self.command()
    def _key(self, _):
        if self.enabled and time.monotonic() >= self.armed_at: self.command()
    def _focus(self, event):
        # Ring only for keyboard (Tab) focus, like :focus-visible on the phone.
        self.focused = event.type == tk.EventType.FocusIn and not self.by_mouse
        self.by_mouse = False
        self._paint()

    def add_sliders_icon(self, size: float) -> None:
        """The phone's settings icon (two sliders), drawn from its 24-unit SVG, in place of a label."""
        u = size / 24
        ox, oy = (int(self['width']) - size) / 2, (int(self['height']) - size) / 2
        at = lambda x, y: (ox + x * u, oy + y * u)
        stroke = max(2, round(2 * u))
        for x1, y1, x2, y2 in ((4, 7, 13, 7), (17, 7, 20, 7), (4, 17, 7, 17), (11, 17, 20, 17)):
            self.create_line(*at(x1, y1), *at(x2, y2), width=stroke, capstyle='round', tags='glyph-line')
        for cx, cy in ((15, 7), (9, 17)):
            self.create_oval(*at(cx - 2.2, cy - 2.2), *at(cx + 2.2, cy + 2.2), width=stroke, tags='glyph-ring')
        self._paint()

    def set_text(self, text: str) -> None:
        self.itemconfigure(self.label, text=text)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self._paint()


class PairingWindow:
    """Connection status plus a step-by-step guide: laptop hotspot on, phone joins it, then QR or code."""

    def __init__(self, root, *, code: str, port: int, scheme: str, fallback_host: str, fixed_host: str | None,
                 preview: bool, link, icon_path: Path, updater=None, auto_update: bool = True,
                 just_updated: bool = False, on_updated_dismissed=None, actions=()) -> None:
        self.options = dict(code=code, port=port, scheme=scheme, fallback_host=fallback_host, fixed_host=fixed_host,
                            preview=preview, link=link, icon_path=icon_path, updater=updater, auto_update=auto_update)
        self.root, self.link, self.code = root, link, code
        self.actions = actions  # the tray menu's commands, in groups, for the Settings dialog
        self.dialog = None
        self.updater, self.auto_update, self.just_updated = updater, auto_update, just_updated
        self.on_updated_dismissed = on_updated_dismissed
        # Results of update checks from before this window opened aren't shown again.
        result = updater.snapshot()['result'] if updater else None
        self.result_seen = result[0] if result else None
        self._build()

    def _build(self) -> None:
        """Draw the window from scratch in the current theme (again when the theme button is used)."""
        apply_theme(theme_choice or windows_theme())
        root, options = self.root, self.options
        self.generation = getattr(self, 'generation', 0) + 1  # older refresh loops and threads stop themselves
        self.banner_key, self.banner_widgets = None, []
        self.port, self.scheme = options['port'], options['scheme']
        self.fallback_host, self.fixed_host = options['fallback_host'], options['fixed_host']
        address = hotspot_address()
        self.hotspot = {'state': 'On' if address else 'Off', 'ssid': None, 'clients': None, 'address': address}
        self.host = None
        self.alive = True
        self.window = window = tk.Toplevel(root, bg=BG)
        window.withdraw()
        window.title('CouchPad')
        window.resizable(False, False)
        window.protocol('WM_DELETE_WINDOW', self.close)
        scale = root.winfo_fpixels('1i') / 96  # follow Windows display scaling
        px = self.px = lambda value: round(value * scale)
        families = set(tkfont.families(root))
        pick = lambda *names: next((name for name in names if name in families), names[-1])
        sans, mono = pick('Bahnschrift', 'Segoe UI'), pick('Cascadia Mono', 'Consolas')
        self.sans = sans
        small, body, step_title = (sans, -px(13)), (sans, -px(13), 'bold'), (sans, -px(15), 'bold')
        rule = max(2, px(2))

        width = px(760)
        x0, x1 = px(24), width - px(24)
        c = self.canvas = tk.Canvas(window, width=width, height=10, bg=BG, highlightthickness=0, bd=0)
        y = px(22)

        # Header: logo and name, the theme button, and a badge when input isn't real (--backend mock).
        self.logo = icon_image(options['icon_path'], px(34))
        if self.logo: c.create_image(x0 - px(2), y + px(17), image=self.logo, anchor='w')
        c.create_text(x0 + px(42), y + px(17), text='CouchPad', anchor='w', fill=INK, font=(sans, -px(26), 'bold italic'))
        other = 'light' if THEME == 'dark' else 'dark'
        self.theme_button = PillButton(c, f'{other.title()} theme', self._toggle_theme, px(118), px(34), scale, BG, body)
        c.create_window(x1, y + px(17), window=self.theme_button, anchor='e')
        badge_right = x1 - px(140)
        if self.actions:
            self.settings_menu_button = PillButton(c, '', self._open_dialog, px(46), px(34), scale, BG, body)
            self.settings_menu_button.add_sliders_icon(px(22))
            c.create_window(x1 - px(128), y + px(17), window=self.settings_menu_button, anchor='e')
            badge_right -= px(56)
        if options['preview']:
            badge = c.create_text(badge_right, y + px(17), anchor='e', font=(sans, -px(12), 'bold'),
                                  text='PREVIEW · NO REAL INPUT', fill=INK)
            left, top, right, bottom = c.bbox(badge)
            c.tag_lower(c.create_rectangle(left - px(10), top - px(4), right + px(10), bottom + px(4), fill=SPECTRUM[1],
                                           width=0), badge)
        y += px(34) + px(16)
        # The spectrum band: full colour while a phone is connected, drained while waiting.
        self.band = []
        stripe = width / len(SPECTRUM)
        for i in range(len(SPECTRUM)):
            self.band.append(c.create_rectangle(round(i * stripe), y, round((i + 1) * stripe), y + px(6), width=0))
        y += px(6) + px(18)
        # The update banner appears here when needed and pushes everything below it down.
        self.banner_top, self.banner_space = y, px(62) + px(12)
        self.scale, self.rule = scale, rule
        self.fonts = {'title': (sans, -px(15), 'bold'), 'small': small, 'body': body, 'status': (sans, -px(16), 'bold')}
        # Measurable copies, to cut long text (device names, error messages) before it runs into a button.
        self.metrics = {name: tkfont.Font(window, font=spec) for name, spec in self.fonts.items()}

        # Connection status, with Disconnect while a phone is connected.
        card = px(64)
        rounded(c, x0, y, x1, y + card, px(10), fill=KEY, outline=RULE, width=rule)
        dot = px(6)
        self.dot = c.create_oval(x0 + px(22) - dot, y + card / 2 - dot, x0 + px(22) + dot, y + card / 2 + dot, width=rule)
        self.status = c.create_text(x0 + px(40), y + card / 2 - px(10), anchor='w', fill=INK, font=self.fonts['status'])
        self.detail = c.create_text(x0 + px(40), y + card / 2 + px(12), anchor='w', fill=INK3, font=small)
        self.status_width = (x1 - px(14) - px(116) - px(16)) - (x0 + px(40))  # up to the Disconnect button
        self.disconnect = PillButton(c, 'Disconnect', self._disconnect, px(116), px(36), scale, KEY, body)
        self.disconnect_item = c.create_window(x1 - px(14), y + card / 2, window=self.disconnect, anchor='e')
        y += card + px(14)

        # Left: the three steps. Right: the QR code.
        top = y
        split = x0 + px(440)
        lx, rx0 = x0 + px(24), split + px(14)
        self.steps_right = split - px(20)

        def step(number, title, at):
            r = px(12)  # a colour-coded section number, like a manual's tabs
            c.create_rectangle(lx - r, at - r, lx + r, at + r, fill=SPECTRUM[int(number) - 1], width=0)
            c.create_text(lx, at, text=number, fill='#1b1c1f', font=(sans, -px(14), 'bold'))
            c.create_text(lx + px(24), at, text=title, anchor='w', fill=INK, font=step_title)

        ly = y + px(32)
        step('1', 'Turn on Mobile hotspot on this laptop', ly)
        self.chip_bg = None
        # Hotspot state, beside the settings button: long labels ("Needs internet") don't fit beside the title.
        self.chip = c.create_text(self.steps_right - px(12), ly + px(60), anchor='e', font=(sans, -px(13), 'bold'))
        c.create_text(lx + px(24), ly + px(24), anchor='w', fill=INK3, font=small,
                      text='Windows Settings › Network & internet › Mobile hotspot')
        self.settings_button = PillButton(c, 'Open hotspot settings', self._open_settings, px(196), px(36), scale, BG, body)
        c.create_window(lx + px(24), ly + px(42), window=self.settings_button, anchor='nw')
        ly += px(106)
        step('2', 'Connect your Android phone to it', ly)
        self.network = c.create_text(lx + px(24), ly + px(24), anchor='w', fill=INK2, font=small)
        self.network_width = self.steps_right - (lx + px(24))
        ly += px(58)
        step('3', 'Scan the QR code, or open this address', ly)
        self.address = c.create_text(lx + px(24), ly + px(28), anchor='w', fill=INK, font=(mono, -px(16)))
        c.create_text(lx + px(24), ly + px(54), anchor='w', fill=INK3, font=small, text='and enter this code')
        cap_w, cap_h, gap, group = px(34), px(44), px(6), px(16)
        x, cy = lx + px(24), ly + px(70)
        for i, char in enumerate(self.code):
            rounded(c, x, cy, x + cap_w, cy + cap_h, px(7), fill=KEY, outline=RULE, width=rule)
            c.create_text(x + cap_w / 2, cy + cap_h / 2, text=char, fill=INK, font=(sans, -px(22), 'bold'))
            x += cap_w + (group if i == 2 else gap)
        bottom = cy + cap_h + px(24)

        self.qr_size = px(210)
        self.qr_center = ((rx0 + x1) / 2, top + px(22) + self.qr_size / 2)
        c.create_text(self.qr_center[0], top + px(22) + self.qr_size + px(18), text="Scan with your phone's camera",
                      fill=INK3, font=small)
        bottom = max(bottom, top + px(22) + self.qr_size + px(40))
        c.tag_lower(rounded(c, x0, top, split, bottom, px(10), fill=BG, outline=RULE, width=rule))
        c.tag_lower(rounded(c, rx0, top, x1, bottom, px(10), fill=BG, outline=RULE, width=rule))
        y = bottom + px(16)

        # Actions.
        self.copy = PillButton(c, 'Copy link', self._copy, px(170), px(42), scale, BG, body)
        c.create_window(x0, y, window=self.copy, anchor='nw')
        hide = PillButton(c, 'Hide to tray', self.close, px(170), px(42), scale, BG, body, primary=True)
        c.create_window(x1, y, window=hide, anchor='ne')
        c.create_text(width / 2, y + px(21), fill=INK3, font=(sans, -px(12)), text=f'v{__version__}')
        y += px(42) + px(22)
        c.configure(height=y)
        c.pack()
        self.height = y
        for item in c.find_all():  # everything below the banner slot moves when the banner shows
            box = c.bbox(item)
            if box and box[1] >= self.banner_top - rule - 2:  # outlines widen the box by the stroke
                c.addtag_withtag('body', item)

        themed_title_bar(window)
        self._refresh(self.generation)
        threading.Thread(target=self._watch_hotspot, args=(self.generation,), name='CouchPad-hotspot', daemon=True).start()
        window.update_idletasks()
        screen_w, screen_h = window.winfo_screenwidth(), window.winfo_screenheight()
        window.geometry(f'+{(screen_w - width) // 2}+{max(0, (screen_h - y) // 2 - px(30))}')
        window.bind('<Escape>', lambda _: self.close())
        self.show()

    def _toggle_theme(self) -> None:
        """Switch light/dark for this session: redraw the whole window in the other theme."""
        global theme_choice
        theme_choice = 'light' if THEME == 'dark' else 'dark'
        self.close()
        self._build()

    @property
    def url(self) -> str:
        return f'{self.scheme}://{self.host}:{self.port}/?t={self.code}'

    def _watch_hotspot(self, generation: int) -> None:
        """Ask Windows about the hotspot every few seconds, off the UI thread."""
        current = lambda: self.alive and self.generation == generation
        while current():
            self.hotspot = hotspot_status()
            for _ in range(40):
                if not current(): return
                time.sleep(.1)

    def _draw_qr(self) -> None:
        import qrcode
        c, px = self.canvas, self.px
        c.delete('qr')
        qr = qrcode.QRCode(border=2)
        qr.add_data(self.url)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        module = max(2, (self.qr_size - px(16)) // len(matrix))
        pad, size = px(8), module * len(matrix)
        tile = size + 2 * pad
        # Redrawn when the hotspot changes; follows the update banner like the rest of the body.
        shift = self.banner_space if self.banner_key is not None else 0
        left, top = self.qr_center[0] - tile / 2, self.qr_center[1] - tile / 2 + shift
        rounded(c, left, top, left + tile, top + tile, px(10), fill=QR_LIGHT, outline=RULE, width=self.rule, tags=('qr', 'body'))
        for row, cells in enumerate(matrix):
            for col, dark in enumerate(cells):
                if dark:
                    qx, qy = left + pad + col * module, top + pad + row * module
                    c.create_rectangle(qx, qy, qx + module, qy + module, fill=QR_DARK, width=0, tags=('qr', 'body'))

    def _refresh(self, generation: int) -> None:
        if not self.exists() or generation != self.generation: return
        c, px, spot = self.canvas, self.px, self.hotspot
        # Address and QR follow the hotspot: the laptop is always reachable there at 192.168.137.1.
        host = self.fixed_host or (spot['address'] if spot['state'] == 'On' and spot['address'] else self.fallback_host)
        if host != self.host:
            self.host = host
            c.itemconfigure(self.address, text=f'{self.scheme}://{host}:{self.port}')
            self._draw_qr()
        on = spot['state'] == 'On'
        label = {'On': 'On', 'InTransition': 'Starting…', 'NoInternet': 'Needs internet'}.get(spot['state'], 'Off')
        c.itemconfigure(self.chip, text=f'●  {label}', fill=OK if on else BAD)
        if self.chip_bg: c.delete(self.chip_bg)
        l, t, r, b = c.bbox(self.chip)
        self.chip_bg = rounded(c, l - px(10), t - px(5), r + px(10), b + px(5), px(6), fill=KEY, outline=RULE, width=self.rule, tags='body')
        c.tag_lower(self.chip_bg, self.chip)
        ssid, clients = spot.get('ssid'), spot.get('clients')
        if on and ssid:
            name = ssid if len(ssid) <= 34 else ssid[:33] + '…'
            joined = f'  ·  {clients} connected' if clients else ''
            c.itemconfigure(self.network, text=fit(self.metrics['small'], f'Wi-Fi name: {name}{joined}', self.network_width))
        elif on:
            c.itemconfigure(self.network, text="Pick this laptop's hotspot in the phone's Wi-Fi list")
        else:
            c.itemconfigure(self.network, text='Turn the hotspot on first, then join it from the phone')

        info = self.link.status() if self.link else None
        if info:
            colour, status, detail = OK, f'Connected · {info["device"]}', f'{info["host"]} · {connected_for(info["since"])}'
        else:
            kicked = self.link.last_kick if self.link else None
            left = int(kicked['until'] - time.time()) + 1 if kicked else 0
            if left > 0:  # just disconnected from here: it can't come straight back
                colour, status, detail = BAD, 'Disconnected', f'{kicked["device"]} can reconnect in {left} s'
            else:
                colour, status, detail = INK3, 'Waiting for your phone', 'Follow the three steps below'
        # Like the phone: a solid dot when connected, a hollow ring otherwise; the band lights up too.
        c.itemconfigure(self.dot, fill=colour if info else '', outline=colour)
        for stripe, hue in zip(self.band, SPECTRUM):
            c.itemconfigure(stripe, fill=hue if info else BAND_OFF)
        c.itemconfigure(self.status, text=fit(self.metrics['status'], status, self.status_width))
        c.itemconfigure(self.detail, text=fit(self.metrics['small'], detail, self.status_width))
        c.itemconfigure(self.disconnect_item, state='normal' if info else 'hidden')
        self.disconnect.set_enabled(True)
        self._show_banner(self._banner_spec())
        self.window.after(500, self._refresh, generation)

    # ---------- Update banner ----------

    def _banner_spec(self) -> dict | None:
        """What the banner should say right now, or None to hide it."""
        snap = self.updater.snapshot() if self.updater else None
        if snap and self.updater.installing:
            return {'title': f'Installing CouchPad {snap["version"]}…',
                    'sub': 'CouchPad closes and reopens by itself in a few seconds.'}
        if snap and snap['state'] == 'ready':
            sub = ('Required update. It installs once no phone is connected.' if snap['required'] else
                   'It installs by itself once no phone is connected and this window is closed.' if self.auto_update else
                   'Click Update now to install it.')
            return {'title': f'CouchPad {snap["version"]} is ready', 'sub': sub,
                    'secondary': ("What's new", lambda: webbrowser.open(snap['notes'])),
                    'primary': ('Update now', self._update_now)}
        if snap and snap['state'] == 'downloading':
            return {'title': f'Downloading CouchPad {snap["version"]}…  {int(snap["progress"] * 20) * 5}%',
                    'sub': 'You can keep using CouchPad while it downloads.'}
        if snap and snap['manual']:
            return {'title': 'Checking for updates…', 'sub': 'This takes a few seconds.'}
        result = snap['result'] if snap else None
        if result and result[0] != self.result_seen:
            number, kind, detail = result
            ok = ('OK', lambda: self._dismiss_result(number))
            if kind == 'up_to_date':
                return {'title': 'CouchPad is up to date', 'sub': f'You have the latest version, {detail}.', 'primary': ok}
            reason = detail.removeprefix("Couldn't check for updates: ")
            return {'title': "Couldn't check for updates", 'sub': reason if len(reason) <= 64 else reason[:63] + '…',
                    'secondary': ('Try again', self._check_again), 'primary': ok}
        if self.just_updated:
            return {'title': f'Updated to CouchPad {__version__}', 'sub': 'Thanks for keeping CouchPad up to date.',
                    'secondary': ("What's new", lambda: webbrowser.open(release_notes_url(__version__))),
                    'primary': ('OK', self._dismiss_updated)}
        return None

    def _show_banner(self, spec: dict | None) -> None:
        key = None if spec is None else (spec['title'], spec['sub'], 'primary' in spec)
        if key == self.banner_key:
            return
        c, px = self.canvas, self.px
        was_shown, self.banner_key = self.banner_key is not None, key
        c.delete('banner')
        for widget in self.banner_widgets:
            widget.destroy()
        self.banner_widgets = []
        if spec is not None and not was_shown:
            c.move('body', 0, self.banner_space)
            self.height += self.banner_space
        elif spec is None and was_shown:
            c.move('body', 0, -self.banner_space)
            self.height -= self.banner_space
        c.configure(height=self.height)
        if spec is None:
            return
        x0, x1 = px(24), int(c['width']) - px(24)
        top, bottom = self.banner_top, self.banner_top + px(62)
        rounded(c, x0, top, x1, bottom, px(10), fill=KEY, outline=RULE, width=self.rule, tags='banner')
        mid, dot = (top + bottom) / 2, px(6)
        c.create_rectangle(x0 + px(22) - dot, mid - dot, x0 + px(22) + dot, mid + dot, fill=SPECTRUM[1], width=0, tags='banner')
        right = x1 - px(14)
        for key_name, primary in (('primary', True), ('secondary', False)):
            if key_name not in spec:
                continue
            label, command = spec[key_name]
            button = PillButton(c, label, command, px(112), px(34), self.scale, KEY, self.fonts['body'],
                                primary=primary, arm_delay=1.)
            c.create_window(right, mid + px(1), window=button, anchor='e', tags='banner')
            self.banner_widgets.append(button)
            right -= px(112) + px(10)
        room = right + px(10) - px(16) - (x0 + px(36))  # the text stops short of the leftmost button
        c.create_text(x0 + px(36), mid - px(10), anchor='w', text=fit(self.metrics['title'], spec['title'], room),
                      fill=INK, font=self.fonts['title'], tags='banner')
        c.create_text(x0 + px(36), mid + px(11), anchor='w', text=fit(self.metrics['small'], spec['sub'], room),
                      fill=INK2, font=self.fonts['small'], tags='banner')

    def _update_now(self) -> None:
        self.updater.install_requested = True
        self._show_banner(self._banner_spec())

    def _dismiss_updated(self) -> None:
        self.just_updated = False
        if self.on_updated_dismissed: self.on_updated_dismissed()  # so it stays gone when the window reopens
        self._show_banner(self._banner_spec())

    def _dismiss_result(self, number: int) -> None:
        self.result_seen = number
        self._show_banner(self._banner_spec())

    def _check_again(self) -> None:
        self.updater.check_now()
        self._show_banner(self._banner_spec())

    # ---------- Settings dialog ----------

    def _open_dialog(self) -> None:
        """The tray menu's commands as a modal sheet, like the phone's Settings: grouped keys and Done."""
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        px, scale, rule, sans = self.px, self.scale, self.rule, self.sans
        body = self.fonts['body']
        dialog = self.dialog = tk.Toplevel(self.window, bg=BG)
        dialog.withdraw()
        dialog.title('CouchPad settings')
        dialog.resizable(False, False)
        dialog.transient(self.window)
        width = px(380)
        x0, x1 = px(24), width - px(24)
        c = tk.Canvas(dialog, width=width, height=10, bg=BG, highlightthickness=0, bd=0)
        y = px(20)
        c.create_text(x0, y + px(17), text='Settings', anchor='w', fill=INK, font=(sans, -px(24), 'bold italic'))
        done = PillButton(c, 'Done', self._close_dialog, px(96), px(34), scale, BG, body, primary=True)
        c.create_window(x1, y + px(17), window=done, anchor='e')
        y += px(34) + px(12)
        c.create_line(x0, y, x1, y, fill=RULE, width=rule)
        y += px(20)
        toggles = []  # (button, enabled) for keys that only work sometimes, e.g. Disconnect without a phone
        for i, (heading, items) in enumerate(self.actions):
            if heading:  # a small capitals label with a spectrum swatch, like the phone's setting groups
                s = px(5)
                c.create_rectangle(x0, y + px(8) - s, x0 + 2 * s, y + px(8) + s, fill=SPECTRUM[i % len(SPECTRUM)], width=0)
                c.create_text(x0 + px(18), y + px(8), text=heading.upper(), anchor='w', fill=INK2,
                              font=(sans, -px(12), 'bold'))
                y += px(24)
            else:
                y += px(6)
            for label, command, *enabled in items:
                button = PillButton(c, label, lambda command=command: self._run_action(command),
                                    x1 - x0, px(40), scale, BG, body)
                c.create_window(x0, y, window=button, anchor='nw')
                if enabled: toggles.append((button, enabled[0]))
                y += px(40) + px(8)
            y += px(12)
        c.configure(height=y)
        c.pack()

        def refresh() -> None:
            if not dialog.winfo_exists(): return
            for button, enabled in toggles:
                if bool(enabled()) != button.enabled: button.set_enabled(bool(enabled()))
            dialog.after(500, refresh)

        refresh()
        themed_title_bar(dialog)
        dialog.update_idletasks()
        self.window.update_idletasks()
        left = self.window.winfo_rootx() + (self.window.winfo_width() - width) // 2
        top = self.window.winfo_rooty() + max(0, (self.window.winfo_height() - y) // 3)
        dialog.geometry(f'+{max(0, left)}+{max(0, top)}')
        dialog.protocol('WM_DELETE_WINDOW', self._close_dialog)
        dialog.bind('<Escape>', lambda _: self._close_dialog())
        dialog.deiconify()
        dialog.grab_set()  # modal: the window behind waits until Done
        dialog.focus_force()

    def _close_dialog(self) -> None:
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.grab_release()
            self.dialog.destroy()
        self.dialog = None

    def _run_action(self, command) -> None:
        self._close_dialog()  # first: Exit closes the window, and update checks report in its banner
        command()

    def _open_settings(self) -> None:
        try: os.startfile(SETTINGS_URI)
        except OSError: pass

    def _disconnect(self) -> None:
        if self.link and self.link.disconnect():
            self.disconnect.set_enabled(False)
            self.canvas.itemconfigure(self.status, text='Disconnecting…')

    def _copy(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.url)
        self.copy.set_text('Copied ✓')
        self.window.after(1500, lambda: self.exists() and self.copy.set_text('Copy link'))

    def exists(self) -> bool:
        try: return bool(self.window.winfo_exists())
        except tk.TclError: return False

    def show(self) -> None:
        self.window.deiconify()
        self.window.lift()
        self.window.attributes('-topmost', True)  # surface above other apps when opened from the tray
        self.window.after(200, lambda: self.exists() and self.window.attributes('-topmost', False))
        self.window.focus_force()

    def close(self) -> None:
        self.alive = False
        if self.exists(): self.window.destroy()
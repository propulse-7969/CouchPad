"""CouchPad's desktop window, styled like the phone app: espresso surfaces, cream ink, a lamp-orange
accent, and physical keys that sink when pressed. It shows how to connect and who is connected."""
import base64
import ctypes
import os
import struct
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path

from . import __version__
from .hotspot import SETTINGS_URI, hotspot_address, hotspot_status

# The phone app's palette (static/style.css :root).
BG, BG2, SURFACE, RAISED, RAISED_HOVER = '#1a1613', '#211c18', '#2a241f', '#352e28', '#40372f'
LINE, LIP = '#433931', '#0f0c0a'
INK, INK2, INK3 = '#f3eadb', '#c0b29d', '#8a7e6c'
ACCENT, ACCENT_HOVER, ACCENT_INK, ACCENT_LIP = '#ef8048', '#f39462', '#2b1407', '#a24a1f'
OK = '#a8cf80'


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


def dark_title_bar(window) -> None:
    """Windows 10/11: dark title bar in the app's own colours. Older systems keep the default."""
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        # DWMWA_USE_IMMERSIVE_DARK_MODE, then caption, border and title text colours (COLORREF is 0x00BBGGRR).
        for attribute, value in ((20, 1), (35, 0x0013161A), (34, 0x0013161A), (36, 0x00DBEAF3)):
            setting = ctypes.c_int(value)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(setting), ctypes.sizeof(setting))
    except (AttributeError, OSError):
        pass


def connected_for(since: float) -> str:
    minutes = int(time.time() - since) // 60
    if minutes < 1: return 'connected just now'
    if minutes < 60: return f'connected for {minutes} min'
    return f'connected for {minutes // 60} h {minutes % 60} min'


class PillButton(tk.Canvas):
    """The phone app's physical key: a raised face over a darker lip; the face sinks when pressed."""

    def __init__(self, master, text, command, width, height, scale, bg, font, primary=False):
        self.lip = max(2, round(3 * scale))
        super().__init__(master, width=width, height=height + self.lip, bg=bg, highlightthickness=0,
                         bd=0, takefocus=1, cursor='hand2')
        self.command, self.primary, self.enabled = command, primary, True
        self.hover = self.pressed = self.focused = self.by_mouse = False
        radius = round(12 * scale)
        self.base = rounded(self, 0, self.lip, width, height + self.lip, radius, fill=ACCENT_LIP if primary else LIP)
        self.face = rounded(self, 0, 0, width, height, radius, tags='face')
        self.label = self.create_text(width / 2, height / 2, text=text, font=font, tags='face')
        for event, handler in (('<Enter>', self._enter), ('<Leave>', self._leave), ('<ButtonPress-1>', self._press),
                               ('<ButtonRelease-1>', self._release), ('<Return>', self._key), ('<space>', self._key),
                               ('<FocusIn>', self._focus), ('<FocusOut>', self._focus)):
            self.bind(event, handler)
        self._paint()

    def _paint(self) -> None:
        if not self.enabled:
            face, ink = SURFACE, INK3
        elif self.primary:
            face, ink = (ACCENT_HOVER if self.hover else ACCENT), ACCENT_INK
        else:
            face, ink = (RAISED_HOVER if self.hover else RAISED), INK
        self.itemconfigure(self.face, fill=face, outline=(INK if self.primary else ACCENT) if self.focused else '', width=2)
        self.itemconfigure(self.label, fill=ink)
        self.configure(cursor='hand2' if self.enabled else 'arrow')

    def _sink(self, down: bool) -> None:
        if down != self.pressed:
            self.move('face', 0, (self.lip - 1) * (1 if down else -1))
            self.pressed = down

    def _enter(self, _): self.hover = True; self._paint()
    def _leave(self, _): self.hover = False; self._sink(False); self._paint()
    def _press(self, _):
        if self.enabled: self.by_mouse = True; self.focus_set(); self._sink(True)
    def _release(self, event):
        was = self.pressed
        self._sink(False)
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        if was and inside and self.enabled: self.command()
    def _key(self, _):
        if self.enabled: self.command()
    def _focus(self, event):
        # Ring only for keyboard (Tab) focus, like :focus-visible on the phone.
        self.focused = event.type == tk.EventType.FocusIn and not self.by_mouse
        self.by_mouse = False
        self._paint()

    def set_text(self, text: str) -> None:
        self.itemconfigure(self.label, text=text)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self._paint()


class PairingWindow:
    """Connection status plus a step-by-step guide: laptop hotspot on, phone joins it, then QR or code."""

    def __init__(self, root, *, code: str, port: int, scheme: str, fallback_host: str, fixed_host: str | None,
                 preview: bool, link, icon_path: Path) -> None:
        self.root, self.link, self.code = root, link, code
        self.port, self.scheme, self.fallback_host, self.fixed_host = port, scheme, fallback_host, fixed_host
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
        serif, sans, mono = pick('Palatino Linotype', 'Georgia'), pick('Segoe UI'), pick('Cascadia Mono', 'Consolas')
        small, body, step_title = (sans, -px(12)), (sans, -px(13), 'bold'), (sans, -px(14), 'bold')

        width = px(760)
        x0, x1 = px(24), width - px(24)
        c = self.canvas = tk.Canvas(window, width=width, height=10, bg=BG, highlightthickness=0, bd=0)
        y = px(24)

        # Header: logo, name, and whether input is real.
        self.logo = icon_image(icon_path, px(34))
        if self.logo: c.create_image(x0 - px(2), y + px(17), image=self.logo, anchor='w')
        c.create_text(x0 + px(40), y + px(17), text='CouchPad', anchor='w', fill=INK, font=(serif, -px(23), 'bold'))
        badge = c.create_text(x1 - px(11), y + px(17), anchor='e', font=(sans, -px(11), 'bold'),
                              text='PREVIEW · NO REAL INPUT' if preview else 'CONTROLLER READY',
                              fill=ACCENT if preview else INK2)
        left, top, right, bottom = c.bbox(badge)
        c.tag_lower(rounded(c, left - px(11), top - px(5), right + px(11), bottom + px(5), px(10), fill=BG2), badge)
        y += px(34) + px(16)

        # Connection status, with Disconnect while a phone is connected.
        card = px(64)
        rounded(c, x0, y, x1, y + card, px(14), fill=SURFACE)
        dot = px(5)
        self.dot = c.create_oval(x0 + px(20) - dot, y + card / 2 - dot, x0 + px(20) + dot, y + card / 2 + dot, width=0)
        self.status = c.create_text(x0 + px(36), y + card / 2 - px(10), anchor='w', fill=INK, font=(sans, -px(15), 'bold'))
        self.detail = c.create_text(x0 + px(36), y + card / 2 + px(12), anchor='w', fill=INK3, font=small)
        self.disconnect = PillButton(c, 'Disconnect', self._disconnect, px(110), px(34), scale, SURFACE, body)
        self.disconnect_item = c.create_window(x1 - px(16), y + card / 2 + px(1), window=self.disconnect, anchor='e')
        y += card + px(14)

        # Left: the three steps. Right: the QR code.
        top = y
        split = x0 + px(440)
        lx, rx0 = x0 + px(22), split + px(14)
        self.steps_right = split - px(20)

        def step(number, title, at):
            r = px(12)
            c.create_oval(lx - r, at - r, lx + r, at + r, fill=RAISED, width=0)
            c.create_text(lx, at, text=number, fill=ACCENT, font=(sans, -px(13), 'bold'))
            c.create_text(lx + px(22), at, text=title, anchor='w', fill=INK, font=step_title)

        ly = y + px(30)
        step('1', 'Turn on Mobile hotspot on this laptop', ly)
        self.chip_bg = None
        self.chip = c.create_text(self.steps_right - px(10), ly, anchor='e', font=(sans, -px(12), 'bold'))
        c.create_text(lx + px(22), ly + px(24), anchor='w', fill=INK3, font=small,
                      text='Windows Settings › Network & internet › Mobile hotspot')
        self.settings_button = PillButton(c, 'Open hotspot settings', self._open_settings, px(190), px(32), scale, BG2, body)
        c.create_window(lx + px(22), ly + px(42), window=self.settings_button, anchor='nw')
        ly += px(104)
        step('2', 'Connect your Android phone to it', ly)
        self.network = c.create_text(lx + px(22), ly + px(24), anchor='w', fill=INK2, font=small)
        ly += px(58)
        step('3', 'Scan the QR code, or open this address', ly)
        self.address = c.create_text(lx + px(22), ly + px(28), anchor='w', fill=INK, font=(mono, -px(16)))
        c.create_text(lx + px(22), ly + px(54), anchor='w', fill=INK3, font=small, text='and enter this code')
        cap_w, cap_h, gap, group, lip = px(34), px(42), px(6), px(16), max(2, px(3))
        x, cy = lx + px(22), ly + px(70)
        for i, char in enumerate(self.code):
            rounded(c, x, cy + lip, x + cap_w, cy + cap_h + lip, px(8), fill=LIP)
            rounded(c, x, cy, x + cap_w, cy + cap_h, px(8), fill=RAISED)
            c.create_text(x + cap_w / 2, cy + cap_h / 2, text=char, fill=INK, font=(mono, -px(21), 'bold'))
            x += cap_w + (group if i == 2 else gap)
        bottom = cy + cap_h + lip + px(22)

        self.qr_size = px(210)
        self.qr_center = ((rx0 + x1) / 2, top + px(22) + self.qr_size / 2)
        c.create_text(self.qr_center[0], top + px(22) + self.qr_size + px(18), text="Scan with your phone's camera",
                      fill=INK3, font=small)
        bottom = max(bottom, top + px(22) + self.qr_size + px(40))
        c.tag_lower(rounded(c, x0, top, split, bottom, px(16), fill=BG2))
        c.tag_lower(rounded(c, rx0 - px(2), top, x1, bottom, px(16), fill=BG2))
        y = bottom + px(16)

        # Actions.
        self.copy = PillButton(c, 'Copy link', self._copy, px(170), px(40), scale, BG, body)
        c.create_window(x0, y, window=self.copy, anchor='nw')
        hide = PillButton(c, 'Hide to tray', self.close, px(170), px(40), scale, BG, body, primary=True)
        c.create_window(x1, y, window=hide, anchor='ne')
        c.create_text(width / 2, y + px(20), fill=INK3, font=(sans, -px(11)),
                      text=f'Keeps running in the tray · right-click the icon to exit · v{__version__}')
        y += px(40) + lip + px(22)
        c.configure(height=y)
        c.pack()

        dark_title_bar(window)
        self._refresh()
        threading.Thread(target=self._watch_hotspot, name='CouchPad-hotspot', daemon=True).start()
        window.update_idletasks()
        screen_w, screen_h = window.winfo_screenwidth(), window.winfo_screenheight()
        window.geometry(f'+{(screen_w - width) // 2}+{max(0, (screen_h - y) // 2 - px(30))}')
        window.bind('<Escape>', lambda _: self.close())
        self.show()

    @property
    def url(self) -> str:
        return f'{self.scheme}://{self.host}:{self.port}/?t={self.code}'

    def _watch_hotspot(self) -> None:
        """Ask Windows about the hotspot every few seconds, off the UI thread."""
        while self.alive:
            self.hotspot = hotspot_status()
            for _ in range(40):
                if not self.alive: return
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
        left, top = self.qr_center[0] - tile / 2, self.qr_center[1] - tile / 2
        rounded(c, left, top, left + tile, top + tile, px(14), fill=INK, tags='qr')
        for row, cells in enumerate(matrix):
            for col, dark in enumerate(cells):
                if dark:
                    qx, qy = left + pad + col * module, top + pad + row * module
                    c.create_rectangle(qx, qy, qx + module, qy + module, fill=BG, width=0, tags='qr')

    def _refresh(self) -> None:
        if not self.exists(): return
        c, px, spot = self.canvas, self.px, self.hotspot
        # Address and QR follow the hotspot: the laptop is always reachable there at 192.168.137.1.
        host = self.fixed_host or (spot['address'] if spot['state'] == 'On' and spot['address'] else self.fallback_host)
        if host != self.host:
            self.host = host
            c.itemconfigure(self.address, text=f'{self.scheme}://{host}:{self.port}')
            self._draw_qr()
        on = spot['state'] == 'On'
        label = {'On': 'On', 'InTransition': 'Starting…', 'NoInternet': 'Needs internet'}.get(spot['state'], 'Off')
        c.itemconfigure(self.chip, text=f'●  {label}', fill=OK if on else ACCENT)
        if self.chip_bg: c.delete(self.chip_bg)
        l, t, r, b = c.bbox(self.chip)
        self.chip_bg = rounded(c, l - px(10), t - px(4), r + px(10), b + px(4), px(10), fill=SURFACE)
        c.tag_lower(self.chip_bg, self.chip)
        ssid, clients = spot.get('ssid'), spot.get('clients')
        if on and ssid:
            name = ssid if len(ssid) <= 34 else ssid[:33] + '…'
            joined = f'  ·  {clients} connected' if clients else ''
            c.itemconfigure(self.network, text=f'Wi-Fi name: {name}{joined}')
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
                colour, status, detail = ACCENT, 'Disconnected', f'{kicked["device"]} can reconnect in {left} s'
            else:
                colour, status, detail = INK3, 'Waiting for your phone', 'Follow the three steps below'
        c.itemconfigure(self.dot, fill=colour)
        c.itemconfigure(self.status, text=status)
        c.itemconfigure(self.detail, text=detail)
        c.itemconfigure(self.disconnect_item, state='normal' if info else 'hidden')
        self.disconnect.set_enabled(True)
        self.window.after(500, self._refresh)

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
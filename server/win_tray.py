"""Windows notification icon using ctypes, attached to Tk's message loop."""
import ctypes as C
from ctypes import wintypes as W
import queue
import threading
from pathlib import Path
from typing import Callable

ICON = Path(__file__).resolve().parent.parent / 'static' / 'couchpad.ico'


class GUID(C.Structure):
    _fields_ = [('a', W.DWORD), ('b', W.WORD), ('c', W.WORD), ('d', W.BYTE * 8)]


class NotifyIconData(C.Structure):
    _fields_ = [('cbSize', W.DWORD), ('hWnd', W.HWND), ('uID', W.UINT),
                ('uFlags', W.UINT), ('uCallbackMessage', W.UINT), ('hIcon', W.HICON),
                ('szTip', W.WCHAR * 128), ('dwState', W.DWORD), ('dwStateMask', W.DWORD),
                ('szInfo', W.WCHAR * 256), ('uVersion', W.UINT),
                ('szInfoTitle', W.WCHAR * 64), ('dwInfoFlags', W.DWORD),
                ('guidItem', GUID), ('hBalloonIcon', W.HICON)]


class WindowsTray:
    """Own a native message window; dispatch menu actions on Tk's thread."""

    def __init__(self, root, actions: list[tuple[str, Callable[[], None]]]) -> None:
        self.root, self.actions = root, actions
        self.user = C.WinDLL('user32', use_last_error=True)
        self.shell = C.WinDLL('shell32', use_last_error=True)
        self.closed = False
        self.pending = queue.SimpleQueue()
        self.ready = threading.Event()
        self.failure = None
        self.callback_message = 0x8001
        self.proc_type = C.WINFUNCTYPE(C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        self.user.LoadIconW.argtypes = [W.HINSTANCE, C.c_void_p]
        self.user.LoadIconW.restype = W.HICON
        self.user.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT]
        self.user.LoadImageW.restype = W.HANDLE
        self.user.GetSystemMetrics.argtypes = [C.c_int]
        self.user.CreatePopupMenu.restype = W.HMENU
        self.user.AppendMenuW.argtypes = [W.HMENU, W.UINT, C.c_size_t, W.LPCWSTR]
        self.user.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, C.c_int, C.c_int, C.c_int, W.HWND, C.c_void_p]
        self.user.TrackPopupMenu.restype = W.UINT
        self.user.DestroyMenu.argtypes = [W.HMENU]
        self.user.SetForegroundWindow.argtypes = [W.HWND]
        self.user.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        self.user.RegisterWindowMessageW.argtypes = [W.LPCWSTR]
        self.shell.Shell_NotifyIconW.argtypes = [W.DWORD, C.POINTER(NotifyIconData)]
        self.shell.Shell_NotifyIconW.restype = W.BOOL
        self.taskbar_created = self.user.RegisterWindowMessageW('TaskbarCreated')
        self.callback = self.proc_type(self._window_proc)
        self.user.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        self.user.DefWindowProcW.restype = C.c_ssize_t
        self.user.DestroyWindow.argtypes = [W.HWND]
        self.thread = threading.Thread(target=self._run, name='CouchPad-tray', daemon=True)
        self.thread.start()
        if not self.ready.wait(5): raise RuntimeError('Tray initialization timed out')
        if self.failure: raise self.failure
        self.poll = root.after(50, self._drain)

    def _drain(self) -> None:
        if self.closed: return
        while not self.pending.empty():
            self.actions[self.pending.get()][1]()
        self.poll = self.root.after(50, self._drain)

    def _run(self) -> None:
        class WindowClass(C.Structure):
            _fields_ = [('style', W.UINT), ('proc', C.c_void_p), ('class_extra', C.c_int),
                        ('window_extra', C.c_int), ('instance', W.HINSTANCE), ('icon', W.HICON),
                        ('cursor', W.HANDLE), ('background', W.HBRUSH),
                        ('menu', W.LPCWSTR), ('name', W.LPCWSTR)]
        kernel = C.WinDLL('kernel32', use_last_error=True)
        kernel.GetModuleHandleW.argtypes = [W.LPCWSTR]
        kernel.GetModuleHandleW.restype = W.HINSTANCE
        self.user.RegisterClassW.argtypes = [C.POINTER(WindowClass)]
        self.user.CreateWindowExW.argtypes = [W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,C.c_void_p]
        self.user.CreateWindowExW.restype = W.HWND
        self.user.GetMessageW.argtypes = [C.POINTER(W.MSG),W.HWND,W.UINT,W.UINT]
        self.user.DispatchMessageW.argtypes = [C.POINTER(W.MSG)]
        self.user.DispatchMessageW.restype = C.c_ssize_t
        self.user.TranslateMessage.argtypes = [C.POINTER(W.MSG)]
        instance = kernel.GetModuleHandleW(None)
        window_class = WindowClass()
        window_class.proc = C.cast(self.callback, C.c_void_p)
        window_class.instance = instance
        window_class.name = 'CouchPadNativeTray'
        try:
            if not self.user.RegisterClassW(C.byref(window_class)):
                raise C.WinError(C.get_last_error())
            self.hwnd = self.user.CreateWindowExW(0, window_class.name, 'CouchPad Tray', 0, 0, 0, 0, 0, None, None, instance, None)
            if not self.hwnd: raise C.WinError(C.get_last_error())
            self._add_icon()
        except BaseException as error:
            self.failure = error
            self.ready.set()
            return
        self.ready.set()
        message = W.MSG()
        while self.user.GetMessageW(C.byref(message), None, 0, 0) > 0:
            self.user.TranslateMessage(C.byref(message))
            self.user.DispatchMessageW(C.byref(message))

    def _add_icon(self) -> None:
        self.icon = NotifyIconData()
        self.icon.cbSize = C.sizeof(NotifyIconData)
        self.icon.hWnd, self.icon.uID = self.hwnd, 1
        self.icon.uFlags = 1 | 2 | 4
        self.icon.uCallbackMessage = self.callback_message
        small = self.user.GetSystemMetrics(49)  # SM_CXSMICON, scaled for DPI
        # IMAGE_ICON from file (LR_LOADFROMFILE); the stock application icon is the fallback.
        self.icon.hIcon = (self.user.LoadImageW(None, str(ICON), 1, small, small, 0x10)
                           or self.user.LoadIconW(None, C.c_void_p(32512)))
        self.icon.szTip = 'CouchPad — double-click to pair; right-click for menu'
        if not self.shell.Shell_NotifyIconW(0, C.byref(self.icon)):
            raise OSError('Could not add the CouchPad notification icon.')

    def _window_proc(self, hwnd, message, wparam, lparam):
        if message == self.taskbar_created and hasattr(self, 'icon'):
            self.shell.Shell_NotifyIconW(0, C.byref(self.icon))
            return 0
        if message == self.callback_message:
            if lparam in (0x203, 0x405):  # WM_LBUTTONDBLCLK, NIN_BALLOONUSERCLICK (notification clicked)
                self.pending.put(0)
            elif lparam == 0x205:  # WM_RBUTTONUP
                menu = self.user.CreatePopupMenu()
                try:
                    for i, (title, _) in enumerate(self.actions, 1):
                        self.user.AppendMenuW(menu, 0, i, title)
                    point = W.POINT()
                    self.user.GetCursorPos(C.byref(point))
                    self.user.SetForegroundWindow(hwnd)
                    selected = self.user.TrackPopupMenu(menu, 0x100 | 2, point.x, point.y, 0, hwnd, None)
                    if selected:
                        self.pending.put(selected - 1)
                    self.user.PostMessageW(hwnd, 0, 0, 0)
                finally:
                    self.user.DestroyMenu(menu)
            return 0
        if message == 0x10:  # WM_CLOSE
            self.shell.Shell_NotifyIconW(2, C.byref(self.icon))
            self.user.DestroyWindow(hwnd)
            return 0
        if message == 2:  # WM_DESTROY
            self.user.PostQuitMessage(0)
            return 0
        return self.user.DefWindowProcW(hwnd, message, wparam, lparam)

    def notify(self, title: str, text: str) -> None:
        """Show a Windows notification from the tray icon (a toast on Windows 10/11).
        Clicking it opens the first tray action, the CouchPad window."""
        if self.closed or not hasattr(self, 'icon'): return
        self.icon.szInfoTitle = title[:63]
        self.icon.szInfo = text[:255]
        self.icon.dwInfoFlags = 4  # NIIF_USER: use CouchPad's own icon
        self.icon.hBalloonIcon = self.icon.hIcon
        self.icon.uFlags = 1 | 2 | 4 | 0x10  # message, icon, tip, info
        self.shell.Shell_NotifyIconW(1, C.byref(self.icon))
        self.icon.uFlags = 1 | 2 | 4  # later modifications must not show it again
        self.icon.szInfo = ''

    def set_tip(self, text: str) -> None:
        """Update the hover text, e.g. with the connection status (NIM_MODIFY)."""
        if self.closed or not hasattr(self, 'icon'): return
        self.icon.szTip = text[:127]
        self.shell.Shell_NotifyIconW(1, C.byref(self.icon))

    def close(self) -> None:
        """Remove the icon and stop its message loop once."""
        if self.closed: return
        self.closed = True
        self.root.after_cancel(self.poll)
        self.user.PostMessageW(self.hwnd, 0x10, 0, 0)
        self.thread.join(timeout=3)

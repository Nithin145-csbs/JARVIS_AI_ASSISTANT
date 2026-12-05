import ctypes
import os
import subprocess
import threading
from pathlib import Path
from urllib.parse import quote_plus
import webbrowser


def capture_privacy(hwnd, enabled):
    if os.name != 'nt':
        return False, 'Capture exclusion is supported only on compatible Windows versions.'
    from ctypes import wintypes
    u = ctypes.WinDLL('user32', use_last_error=True)
    setter = u.SetWindowDisplayAffinity
    setter.argtypes = [wintypes.HWND, wintypes.DWORD]
    setter.restype = wintypes.BOOL
    if not setter(hwnd, 0x11 if enabled else 0):
        return False, f'Windows rejected capture setting (error {ctypes.get_last_error()}).'
    actual = wintypes.DWORD()
    getter = u.GetWindowDisplayAffinity
    getter.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    getter.restype = wintypes.BOOL
    ok = bool(getter(hwnd, ctypes.byref(actual))) and actual.value == (0x11 if enabled else 0)
    return ok, 'Capture setting requested and verified by Windows; not a guarantee against capture.' if ok else 'Capture setting could not be verified.'


def action_for(text):
    q = text.strip().rstrip('.!').lower()
    apps = {'open notepad':'notepad.exe','open calculator':'calc.exe','open file explorer':'explorer.exe','open vs code':'code','open visual studio code':'code'}
    if q in apps:
        return ('app', apps[q])
    if q == 'open browser':
        return ('url', 'https://www.google.com/')
    if q == 'open downloads':
        return ('folder', str(Path.home() / 'Downloads'))
    if q.startswith('search browser for ') and q[19:].strip():
        return ('url', 'https://www.google.com/search?q=' + quote_plus(text.strip()[19:]))
    return None


def execute_action(action):
    kind, value = action
    if kind == 'app':
        if os.name != 'nt':
            raise RuntimeError('This application launcher is designed for Windows.')
        if value == 'code':
            candidates = [Path(os.getenv('LOCALAPPDATA',''))/'Programs/Microsoft VS Code/Code.exe', Path(os.getenv('ProgramFiles','C:/Program Files'))/'Microsoft VS Code/Code.exe']
            target = next((str(x) for x in candidates if x.is_file()), None)
            if not target:
                raise RuntimeError('VS Code was not found in its standard installation folders.')
            value = target
        subprocess.Popen([value], shell=False)
    elif kind == 'folder':
        if os.name != 'nt':
            raise RuntimeError('This folder launcher is designed for Windows.')
        os.startfile(value)
    elif kind == 'url':
        if not webbrowser.open(value):
            raise RuntimeError('Could not open the default browser.')
    else:
        raise ValueError('Unsupported action.')
    return 'Opened the requested app, folder or browser.'


class Hotkey:
    def __init__(self, callback, failure):
        self.thread_id = None
        self.thread = None
        if os.name != 'nt':
            return
        def run():
            from ctypes import wintypes
            u = ctypes.windll.user32
            self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
            if not u.RegisterHotKey(None, 1, 0x4000 | 0x0002 | 0x0004, ord('J')):
                failure('Ctrl+Shift+J could not be registered; use the tray icon.')
                return
            msg = wintypes.MSG()
            try:
                while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == 0x0312:
                        callback()
            finally:
                u.UnregisterHotKey(None, 1)
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def close(self):
        if self.thread_id and os.name == 'nt':
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)

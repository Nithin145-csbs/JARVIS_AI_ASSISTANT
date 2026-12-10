import ctypes
import os
import re
import shutil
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


APP_ALIASES = {
    'notepad': 'notepad.exe', 'calculator': 'calc.exe', 'calc': 'calc.exe',
    'file explorer': 'explorer.exe', 'windows explorer': 'explorer.exe', 'explorer': 'explorer.exe',
    'vs code': 'code', 'vscode': 'code', 'visual studio code': 'code',
    'paint': 'mspaint.exe', 'task manager': 'Taskmgr.exe',
    'chrome': 'chrome.exe', 'google chrome': 'chrome.exe',
    'edge': 'msedge.exe', 'microsoft edge': 'msedge.exe',
    'word': 'WINWORD.EXE', 'microsoft word': 'WINWORD.EXE',
    'excel': 'EXCEL.EXE', 'microsoft excel': 'EXCEL.EXE',
    'powerpoint': 'POWERPNT.EXE', 'microsoft powerpoint': 'POWERPNT.EXE',
}
WEB_ALIASES = {
    'browser': 'https://www.google.com/', 'google': 'https://www.google.com/',
    'youtube': 'https://www.youtube.com/', 'gmail': 'https://mail.google.com/',
    'github': 'https://github.com/', 'chatgpt': 'https://chatgpt.com/',
}
FOLDER_ALIASES = {'downloads': 'Downloads', 'documents': 'Documents', 'desktop': 'Desktop'}


def action_for(text):
    q = re.sub(r'\s+', ' ', text.strip()).rstrip('.!? ').strip()
    q = re.sub(r'^(?:(?:hey|hi|hello|ok|okay)\s+)?jarvis\b[,:!?.\s]*', '', q, flags=re.I)
    q = re.sub(r'^(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+|i\s+want\s+you\s+to\s+)?(?:please\s+)?', '', q, flags=re.I)
    q = re.sub(r'[ ,]+(?:please|for me|for me please|please for me)$', '', q, flags=re.I).strip().rstrip('.!? ')
    search = re.fullmatch(r'(?:search browser for|search google for|google search for|search the web for)\s+(.+)', q, flags=re.I)
    if search:
        return ('url', 'https://www.google.com/search?q=' + quote_plus(search.group(1)))
    match = re.fullmatch(r'(?:open|launch|start)\s+(?:the\s+)?(.+)', q, flags=re.I)
    if not match:
        return None
    name = match.group(1).lower().strip()
    name = re.sub(r'\s+(?:app|application|folder)$', '', name)
    if name in APP_ALIASES:
        return ('app', APP_ALIASES[name])
    if name in WEB_ALIASES:
        return ('url', WEB_ALIASES[name])
    if name in FOLDER_ALIASES:
        return ('folder', str(Path.home() / FOLDER_ALIASES[name]))
    if name in {'settings', 'windows settings'}:
        return ('settings', 'ms-settings:')
    return None


def resolve_app(value):
    if value == 'code':
        names = ['Microsoft VS Code/Code.exe']
        exe = 'Code.exe'
    else:
        exe = value
        names = {
            'chrome.exe': ['Google/Chrome/Application/chrome.exe'],
            'msedge.exe': ['Microsoft/Edge/Application/msedge.exe'],
        }.get(value.lower(), [])
    roots = [os.getenv('ProgramFiles'), os.getenv('ProgramFiles(x86)'), os.getenv('LOCALAPPDATA')]
    if os.getenv('LOCALAPPDATA'):
        roots.append(str(Path(os.environ['LOCALAPPDATA']) / 'Programs'))
    for root in filter(None, roots):
        for name in names:
            candidate = Path(root) / name
            if candidate.is_file():
                return str(candidate)
    if os.name == 'nt':
        import winreg
        key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths' + '\\' + exe
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for view in (0, winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as handle:
                        candidate = Path(os.path.expandvars(winreg.QueryValueEx(handle, None)[0].strip('"')))
                        if candidate.is_file():
                            return str(candidate)
                except OSError:
                    pass
        system = Path(os.getenv('SystemRoot', r'C:\Windows')) / 'System32' / exe
        if system.is_file():
            return str(system)
    found = shutil.which(exe)
    if found:
        return found
    raise RuntimeError(f'{exe} was not found. Check whether the application is installed.')


def execute_action(action):
    kind, value = action
    if kind == 'app':
        if os.name != 'nt':
            raise RuntimeError('This application launcher is designed for Windows.')
        if value not in APP_ALIASES.values():
            raise ValueError('Application is not on the supported list.')
        subprocess.Popen([resolve_app(value)], shell=False)
    elif kind == 'folder':
        if os.name != 'nt':
            raise RuntimeError('This folder launcher is designed for Windows.')
        os.startfile(value)
    elif kind == 'settings':
        if os.name != 'nt' or value != 'ms-settings:':
            raise ValueError('Unsupported settings action.')
        os.startfile(value)
    elif kind == 'url':
        if not webbrowser.open(value):
            raise RuntimeError('Could not open the default browser.')
    else:
        raise ValueError('Unsupported action.')
    return 'Sent the request to open the app, folder or browser.'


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

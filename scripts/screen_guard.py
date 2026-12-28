#!/usr/bin/env python3
"""Read the session lock state without opening apps or attempting unlock."""
import json
import subprocess
import sys
from datetime import datetime, timezone


def interpret(payload):
    if isinstance(payload, dict) and type(payload.get('SessionLocked')) is bool:
        locked = payload['SessionLocked']
        return {'status': 'locked' if locked else 'unlocked',
                'allow_ui': not locked, 'screen_locked': locked}
    if isinstance(payload, dict) and type(payload.get('SessionFlags')) is int:
        flags = payload['SessionFlags'] & 0xFFFFFFFF
        # Windows 8+/10/11: 0 locked, 1 unlocked, 0xFFFFFFFF unknown.
        if flags == 0:
            return {'status': 'locked', 'allow_ui': False, 'screen_locked': True}
        if flags == 1:
            return {'status': 'unlocked', 'allow_ui': True, 'screen_locked': False}
        return {'status': 'unknown', 'allow_ui': False, 'screen_locked': None}
    roots = payload if isinstance(payload, list) else [payload]
    flags = [root['IOConsoleLocked'] for root in roots
             if isinstance(root, dict) and type(root.get('IOConsoleLocked')) is bool]
    if not flags:
        return {'status': 'unknown', 'allow_ui': False, 'screen_locked': None}
    locked = any(flags)
    return {'status': 'locked' if locked else 'unlocked',
            'allow_ui': not locked, 'screen_locked': locked}


def _stamp(result, source):
    return {**result, 'source': source,
            'observed_at': datetime.now(timezone.utc).isoformat()}


def _check_macos():
    import plistlib
    try:
        raw = subprocess.check_output(['/usr/sbin/ioreg', '-n', 'Root', '-d1', '-a'],
                                      timeout=5, stderr=subprocess.DEVNULL)
        return _stamp(interpret(plistlib.loads(raw)), 'IORegistry.IOConsoleLocked')
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, plistlib.InvalidFileException):
        return _stamp(interpret(None), 'IORegistry.IOConsoleLocked')


def _wts_session_flags():
    import ctypes
    from ctypes import wintypes

    wtsapi32 = ctypes.WinDLL('wtsapi32', use_last_error=True)
    wtsapi32.WTSQuerySessionInformationW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
    wtsapi32.WTSQuerySessionInformationW.restype = wintypes.BOOL
    wtsapi32.WTSFreeMemory.argtypes = [ctypes.c_void_p]

    buffer = ctypes.c_void_p()
    length = wintypes.DWORD()
    # WTS_CURRENT_SERVER_HANDLE=0, WTS_CURRENT_SESSION=0xFFFFFFFF, WTSSessionInfoEx=25
    ok = wtsapi32.WTSQuerySessionInformationW(
        None, 0xFFFFFFFF, 25, ctypes.byref(buffer), ctypes.byref(length))
    if not ok or not buffer.value or length.value < 16:
        if buffer.value:
            wtsapi32.WTSFreeMemory(buffer)
        return None
    raw = ctypes.string_at(buffer.value, length.value)
    wtsapi32.WTSFreeMemory(buffer)
    level = int.from_bytes(raw[0:4], 'little')
    if level != 1:
        return None
    # x64 WTSINFOEX pads Level to 8 bytes; x86 does not. SessionFlags follows
    # SessionId and SessionState in WTSINFOEX_LEVEL1.
    for flags_at in (16, 12):
        if length.value >= flags_at + 4:
            flags = int.from_bytes(raw[flags_at:flags_at + 4], 'little', signed=True)
            if flags in (0, 1, -1):
                return flags & 0xFFFFFFFF if flags != -1 else 0xFFFFFFFF
    return None


def _input_desktop_locked():
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user32.OpenInputDesktop.restype = wintypes.HANDLE
    user32.GetUserObjectInformationW.argtypes = [
        wintypes.HANDLE, wintypes.INT, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
    user32.GetUserObjectInformationW.restype = wintypes.BOOL
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    user32.CloseDesktop.restype = wintypes.BOOL

    desktop = user32.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
    if not desktop:
        return None
    try:
        name = ctypes.create_unicode_buffer(256)
        needed = wintypes.DWORD()
        if not user32.GetUserObjectInformationW(desktop, 2, name, 512, ctypes.byref(needed)):
            return None
        label = name.value.lower()
        if label == 'default':
            return False
        if 'winlogon' in label:
            return True
        return True
    finally:
        user32.CloseDesktop(desktop)


def _check_windows():
    try:
        locked = _input_desktop_locked()
        if locked is not None:
            return _stamp(interpret({'SessionLocked': locked}), 'Win32.OpenInputDesktop')
        flags = _wts_session_flags()
        if flags is not None:
            result = interpret({'SessionFlags': flags})
            if result['status'] != 'unknown':
                return _stamp(result, 'WTSSessionInfoEx.SessionFlags')
        return _stamp(interpret(None), 'Win32.sessionLock')
    except (OSError, ValueError, TypeError, AttributeError):
        return _stamp(interpret(None), 'Win32.sessionLock')


def check():
    if sys.platform == 'win32':
        return _check_windows()
    if sys.platform == 'darwin':
        return _check_macos()
    return _stamp(interpret(None), 'unsupported.platform')


if __name__ == '__main__':
    print(json.dumps(check(), separators=(',', ':')))

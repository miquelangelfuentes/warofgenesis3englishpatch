"""Opt-in, keyboard-only battle testing helper for the owned native test copy.

F9 types documented in-game 'dukja' (kill enemies). F8 types 'igo'
(reduce enemy HP). F7 types 'salja' (heal allies). Codes are not a
guaranteed mission win: some mission objectives are not enemy defeat.
This does not edit game memory, save files, DLLs, or registry.
"""
from __future__ import annotations

import argparse
import ctypes
from pathlib import Path
import sys
import time

HOTKEY_CODES = {0x78: "dukja", 0x77: "igo", 0x76: "salja"}  # F9/F8/F7
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
KEYEVENTF_SCANCODE = 0x0008
KEYEVENTF_KEYUP = 0x0002


class DebugHelperError(RuntimeError):
    pass


def allowed_game_path(image: Path, test_game: Path) -> bool:
    """Never send keys to a foreign window or to the pristine source."""
    try:
        image = image.resolve(strict=True)
        root = test_game.resolve(strict=True)
        return image.suffix.lower() == ".exe" and (
            image.parent == root or root in image.parents
        )
    except (OSError, RuntimeError):
        return False


def current_foreground_image(user32, kernel32) -> Path | None:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return None
    try:
        name = ctypes.create_unicode_buffer(32768)
        length = ctypes.c_ulong(len(name))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(length)):
            return None
        return Path(name.value)
    finally:
        kernel32.CloseHandle(handle)


def send_ascii_scancodes(text: str, user32, delay: float) -> None:
    """Physical key press/release; respects existing Windows keyboard layout."""
    if not text.isascii() or not text.isalpha() or text.lower() != text:
        raise DebugHelperError("Only lowercase ASCII cheat words may be sent")
    if not 0.02 <= delay <= 0.3:
        raise DebugHelperError("Delay must be 20–300 milliseconds")
    # The user must trigger the hotkey while a game character has an active
    # turn. We never automatically poll for or assume victory.
    for char in text:
        vk = ord(char.upper())
        scan = user32.MapVirtualKeyW(vk, 0)
        if not scan:
            raise DebugHelperError(f"No scan code for {char!r}")
        user32.keybd_event(vk, scan, 0, 0)
        time.sleep(delay)
        user32.keybd_event(vk, scan, KEYEVENTF_KEYUP, 0)
        time.sleep(delay)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True,
                   help="Exact disposable patched game directory, NOT the pristine source")
    p.add_argument("--run", action="store_true", help="Enable Windows hotkeys F7/F8/F9")
    p.add_argument("--key-delay", type=float, default=0.045)
    args = p.parse_args()
    print("F9: dukja (enemy defeat, not guaranteed mission victory)")
    print("F8: igo (enemy HP to 1, reported)")
    print("F7: salja (party HP/energy refill, reported)")
    print("Use ONLY on a disposable save while a player turn is active.")
    print("No executable patch, no save modification, no memory write.")
    if not args.run:
        print("Dry mode: hotkeys not enabled. Add --run to monitor the game.")
        return
    if sys.platform != "win32":
        p.exit(2, "Windows-only keyboard input helper.\n")
    if not args.game.is_dir() or not (args.game / "G3Launch.exe").is_file():
        p.exit(2, "Not a recognized disposable game directory.\n")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    # Correct pointer-size return types (64-bit Python needs pointer-width handles).
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    user32.GetWindowThreadProcessId.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    kernel32.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.QueryFullProcessImageNameW.argtypes = (
        ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p
    )
    kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
    user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
    user32.MapVirtualKeyW.argtypes = (ctypes.c_uint, ctypes.c_uint)
    user32.keybd_event.argtypes = (ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ulong, ctypes.c_size_t)
    print("Debug hotkeys armed only when a window inside the selected game directory is focused.")
    print("Close this terminal or press Ctrl+C to stop. Game must be launched separately.")
    previous = {key: False for key in HOTKEY_CODES}
    try:
        while True:
            current = current_foreground_image(user32, kernel32)
            matching = current is not None and allowed_game_path(current, args.game)
            for key, word in HOTKEY_CODES.items():
                down = bool(user32.GetAsyncKeyState(key) & 0x8000)
                if matching and down and not previous[key]:
                    try:
                        send_ascii_scancodes(word, user32, args.key_delay)
                        print(f"Entered '{word}'. Check whether the actual objective and next scene completed.")
                    except DebugHelperError as exc:
                        print(f"Input refused: {exc}", file=sys.stderr)
                previous[key] = down
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nDebug hotkeys disabled.")


if __name__ == "__main__":
    main()

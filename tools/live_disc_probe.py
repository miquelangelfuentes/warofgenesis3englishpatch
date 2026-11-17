"""Read-only live telemetry for a verified alpha.dll logical-disc index.

Used to RESEARCH whether in-game episode/chapter transitions expose a
safe soundtrack selector. Does not switch tracks, change process memory,
patch the engine, modify the registry, or interact with game input.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import time

MODULE_RVA = 0x11F2F8  # Reverse-engineered from static disc-prompt bypasses
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class DiscProbeError(ValueError):
    pass


def logical_disc_label(value: int) -> str:
    if value in (0, 1, 2, 3):
        return f"candidate_disc_index_{value}"
    return "unknown_not_safe_for_automatic_audio_switching"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pid", type=int, required=True,
                   help="PID of the disposable game process")
    p.add_argument("--seconds", type=float, default=45,
                   help="Time window to observe transitions, 1–600 seconds")
    p.add_argument("--interval", type=float, default=0.25)
    args = p.parse_args()
    if sys.platform != "win32":
        p.exit(2, "This read-only process probe is Windows-only.\n")
    if args.pid <= 0 or not 1 <= args.seconds <= 600 or not .1 <= args.interval <= 5:
        p.exit(2, "Invalid PID or monitoring interval.\n")
    from ctypes import wintypes
    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize",wintypes.DWORD),("th32ModuleID",wintypes.DWORD),
            ("th32ProcessID",wintypes.DWORD),("GlblcntUsage",wintypes.DWORD),
            ("ProccntUsage",wintypes.DWORD),("modBaseAddr",ctypes.c_void_p),
            ("modBaseSize",wintypes.DWORD),("hModule",ctypes.c_void_p),
            ("szModule",wintypes.WCHAR * 256),
            ("szExePath",wintypes.WCHAR * 260),
        ]
    kernel = ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD,wintypes.DWORD)
    kernel.Module32FirstW.argtypes = (ctypes.c_void_p,ctypes.POINTER(MODULEENTRY32W))
    kernel.Module32NextW.argtypes = (ctypes.c_void_p,ctypes.POINTER(MODULEENTRY32W))
    kernel.OpenProcess.argtypes = (wintypes.DWORD,wintypes.BOOL,wintypes.DWORD)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.ReadProcessMemory.argtypes = (
        ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,
        ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)
    )
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    snapshot = kernel.CreateToolhelp32Snapshot(
        TH32CS_SNAPMODULE|TH32CS_SNAPMODULE32,args.pid
    )
    if snapshot == INVALID_HANDLE_VALUE or not snapshot:
        p.exit(2, "Cannot enumerate game modules; check PID and process rights.\n")
    target = None
    try:
        item = MODULEENTRY32W()
        item.dwSize = ctypes.sizeof(item)
        ok = kernel.Module32FirstW(snapshot,ctypes.byref(item))
        while ok:
            if item.szModule.lower() == "alpha.dll":
                target = {"base":int(item.modBaseAddr),"path":str(item.szExePath),
                          "size":int(item.modBaseSize)}
                break
            ok = kernel.Module32NextW(snapshot,ctypes.byref(item))
    finally:
        kernel.CloseHandle(snapshot)
    if target is None or target["size"] <= MODULE_RVA + 4:
        p.exit(2, "alpha.dll missing, or its address range does not include disc state.\n")
    # The target module must be the known engine binary, not an arbitrary PID.
    image = Path(target["path"])
    try:
        if not image.is_file() or image.name.lower() != "alpha.dll":
            raise DiscProbeError("Cannot verify target alpha.dll on disk")
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        import native_cd_audio as native
        if digest not in (native.OFFICIAL_DLL,native.PATCHED_DLL):
            raise DiscProbeError("Unrecognized alpha.dll hash; refusing to interpret internal state")
    except (OSError,DiscProbeError) as exc:
        p.exit(2, f"Module integrity preflight failed: {exc}\n")
    handle = kernel.OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION,False,args.pid)
    if not handle:
        p.exit(2, "ReadProcessMemory permission denied; no process modifications made.\n")
    print(json.dumps({"status":"read-only-monitoring","module_hash":digest,
                      "module_base":hex(target["base"]),
                      "observed_rva":hex(MODULE_RVA),
                      "warning":"Candidate disc index; not validated CD-DA soundtrack selector"}))
    before = None
    end = time.monotonic()+args.seconds
    try:
        while time.monotonic() < end:
            val = ctypes.c_uint32()
            count = ctypes.c_size_t()
            at = target["base"] + MODULE_RVA
            success = kernel.ReadProcessMemory(
                handle,ctypes.c_void_p(at),ctypes.byref(val),4,ctypes.byref(count)
            )
            if not success or count.value != 4:
                print(json.dumps({"status":"read-failed-or-process-terminated"}))
                break
            if val.value != before:
                print(json.dumps({"status":"disc-index-transition","elapsed_seconds":round(args.seconds-(end-time.monotonic()),2),
                                  "raw_value":val.value,
                                  "interpretation":logical_disc_label(val.value)}),
                      flush=True)
                before=val.value
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print(json.dumps({"status":"stopped-by-tester"}))
    finally:
        kernel.CloseHandle(handle)


if __name__ == "__main__":
    main()

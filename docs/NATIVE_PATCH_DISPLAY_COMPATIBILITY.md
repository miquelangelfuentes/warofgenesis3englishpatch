# Windows 11: “Current Color Depth is not 16bit”

**Reported regression:** the game window starts black and displays
`Critical Error: GENERIC - Current Color Depth is not 16bit`.
This originates in the original game's DirectDraw graphics initialization,
not in the native dialogue compiler, translation catalogue or archive
verification. A garbled Korean window title is a **separate code-page issue**.

## Why the problem appeared after the recent native tests

The previous successful Windows 11 opening tests explicitly used the
application compatibility layer `DWM8And16BitMitigation`. The
`tools/test_native_transitions_windowed.cmd` helper, however, launched
`G3Launch_Windowed.exe` without loading the project's existing
DDrawCompat wrapper or setting that compatibility layer. Windows treats
`G3Launch.exe` and `G3Launch_Windowed.exe` as distinct executables for
per-application compatibility flags.

This is a **plausible regression cause** grounded in launcher differences,
not a diagnosis proven by a new successful gameplay test.

## Recovery

First **close every Genesis III window**. Do not change the global desktop
resolution, rewrite `alpha.dll` or reinstall the English resources
merely to address this error.

From an up-to-date repository checkout, try the normal fullscreen test:

```powershell
.\tools\test_native_transitions.cmd
```

Then try the corrected windowed test:

```powershell
.\tools\test_native_transitions_windowed.cmd
```

The updated PowerShell helper:
1. Sets `DWM8And16BitMitigation` **temporarily for the selected executable**
   in `HKCU\...\AppCompatFlags\Layers` and restores the previous value
   after the game exits.
2. With `-DirectDrawCompat`, temporarily copies
   `patch/DDrawCompat/ddraw.dll` and `DDrawCompat.ini` next to the
   disposable game's executable; the windowed CMD launcher now requests
   this option automatically.
3. Refuses to overwrite an existing `ddraw.dll` or
   `DDrawCompat.ini`. After closing the game it removes **only the
   compatibility files that the helper itself added**.
4. Retains the existing temporary CD-root drive and registry handling.

If a previous wrapper already exists in the game directory, **inspect it
before proceeding**; do not overwrite or delete unknown files. The
code-only Milestone 4 preview intentionally omits `ddraw.dll`, so run
this helper from a full authorized project checkout with
`patch/DDrawCompat` present.

If the error persists in fullscreen and windowed modes, inspect the
`HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers`
entries for the **exact file path being launched** and note whether a
`ddraw.dll` was already present in the target directory. Capture
which helper/command was used and the error text; distinguish the
`G3Launch.exe` and `G3Launch_Windowed.exe` cases.

**This fix is code-reviewed and Windows PowerShell syntax-checked in CI,
but is not a verified gameplay cure until it is rerun on the user's PC.**
Do not count it as a passed Milestone 4 gameplay acceptance gate.

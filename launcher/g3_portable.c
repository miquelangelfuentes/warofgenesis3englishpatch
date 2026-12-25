#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <mmsystem.h>
#include <shellapi.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#include "g3_cdda.h"
#include "g3_config.h"
#include "g3_hooks.h"

typedef int (__stdcall *DoTheGameFn)(const char *cmd_line);

static wchar_t g_mounted_drive[4] = {0};
static wchar_t g_mounted_target[MAX_PATH] = {0};
static char g_mounted_letter = 0;
static int g_drive_mounted = 0;
static int g_cleaned_up = 0;

static void unmount_virtual_drive(void) {
    if (!g_drive_mounted) {
        return;
    }
    BOOL ok = DefineDosDeviceW(
        DDD_REMOVE_DEFINITION | DDD_EXACT_MATCH_ON_REMOVE,
        g_mounted_drive,
        g_mounted_target
    );
    if (!ok) {
        DefineDosDeviceW(DDD_REMOVE_DEFINITION, g_mounted_drive, NULL);
    }
    g3_log("Unmounted virtual CD drive %c:", g_mounted_letter);
    g_drive_mounted = 0;
}

static void g3_cleanup_all(void) {
    if (g_cleaned_up) {
        return;
    }
    g_cleaned_up = 1;
    g3_cdda_shutdown();
    unmount_virtual_drive();
    g3_log_close();
}

static char pick_unused_drive_letter(void) {
    static const char kPreferred[] = "VWXYZFGHIJKLMNOPQRSTU";
    DWORD mask = GetLogicalDrives();
    for (size_t i = 0; kPreferred[i] != '\0'; i++) {
        char ch = kPreferred[i];
        DWORD bit = 1u << (unsigned)(ch - 'A');
        if ((mask & bit) == 0u) {
            return ch;
        }
    }
    return 0;
}

static int mount_virtual_drive(const wchar_t *target_dir) {
    char ch = pick_unused_drive_letter();
    if (!ch) {
        g3_log("ERROR: no unused drive letter available");
        return 0;
    }
    wchar_t drv[4];
    drv[0] = (wchar_t)ch;
    drv[1] = L':';
    drv[2] = L'\0';

    if (!DefineDosDeviceW(0, drv, target_dir)) {
        g3_log("ERROR: DefineDosDeviceW(%c:, ...) failed err=%lu", ch, (unsigned long)GetLastError());
        return 0;
    }

    wcscpy(g_mounted_drive, drv);
    wcsncpy(g_mounted_target, target_dir, MAX_PATH - 1);
    g_mounted_target[MAX_PATH - 1] = L'\0';
    g_mounted_letter = ch;
    g_drive_mounted = 1;

    wchar_t check[16];
    _snwprintf(check, 16, L"%c:\\G3CD_0", (wchar_t)ch);
    if (!g3_file_exists(check)) {
        g3_log("ERROR: mounted drive %c: does not expose G3CD_0", ch);
        unmount_virtual_drive();
        return 0;
    }
    g3_log("Mounted virtual CD drive %c: -> target", ch);
    return 1;
}

static int get_exe_dir(wchar_t *out, size_t cap) {
    DWORD n = GetModuleFileNameW(NULL, out, (DWORD)cap);
    if (n == 0 || n >= cap) {
        return 0;
    }
    wchar_t *slash = wcsrchr(out, L'\\');
    if (!slash) {
        slash = wcsrchr(out, L'/');
    }
    if (!slash) {
        return 0;
    }
    if (slash == out + 2 && out[1] == L':') {
        slash[1] = L'\0';
    } else {
        *slash = L'\0';
    }
    return 1;
}

static void show_error(const wchar_t *msg) {
    MessageBoxW(NULL, msg, L"G3Portable", MB_OK | MB_ICONERROR);
}

static int maybe_relaunch_with_compat_layer(const G3Config *cfg, int *exit_code_out) {
    if (cfg->compat_layer != G3_COMPAT_FORCE) {
        return 0;
    }
    wchar_t marker[8];
    if (GetEnvironmentVariableW(L"G3_PORTABLE_RELAUNCHED", marker, 8) > 0) {
        return 0;
    }
    wchar_t cur_layer[256];
    cur_layer[0] = L'\0';
    GetEnvironmentVariableW(L"__COMPAT_LAYER", cur_layer, 256);
    if (wcsstr(cur_layer, L"DWM8And16BitMitigation") != NULL) {
        return 0;
    }

    wchar_t new_layer[320];
    if (cur_layer[0]) {
        _snwprintf(new_layer, 320, L"%s DWM8And16BitMitigation", cur_layer);
    } else {
        wcscpy(new_layer, L"DWM8And16BitMitigation");
    }
    new_layer[319] = L'\0';

    SetEnvironmentVariableW(L"__COMPAT_LAYER", new_layer);
    SetEnvironmentVariableW(L"G3_PORTABLE_RELAUNCHED", L"1");

    wchar_t cmd_copy[2048];
    wcsncpy(cmd_copy, GetCommandLineW(), 2047);
    cmd_copy[2047] = L'\0';

    wchar_t exe_path[MAX_PATH];
    GetModuleFileNameW(NULL, exe_path, MAX_PATH);

    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof(si));
    memset(&pi, 0, sizeof(pi));
    si.cb = sizeof(si);

    if (!CreateProcessW(exe_path, cmd_copy, NULL, NULL, FALSE, 0, NULL, cfg->exe_dir, &si, &pi)) {
        return 0;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD child_rc = 0;
    GetExitCodeProcess(pi.hProcess, &child_rc);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    *exit_code_out = (int)child_rc;
    return 1;
}

static int run_cdda_dry_run(HMODULE hAlpha, const G3Config *cfg) {
    typedef DWORD (WINAPI *mciSendCommandAFn)(UINT, UINT, DWORD_PTR, DWORD_PTR);
    mciSendCommandAFn pMci = (mciSendCommandAFn)g3_get_iat_entry(hAlpha, "WINMM.dll", "mciSendCommandA");
    if (!pMci) {
        g3_log("DRY_RUN_FAIL: missing WINMM.dll!mciSendCommandA IAT entry");
        return 0;
    }

    MCI_OPEN_PARMSA op;
    memset(&op, 0, sizeof(op));
    op.lpstrDeviceType = "cdaudio";
    if (pMci(0, MCI_OPEN, MCI_OPEN_TYPE, (DWORD_PTR)&op) != 0 || op.wDeviceID != G3_CDDA_DEVID) {
        g3_log("DRY_RUN_FAIL: MCI_OPEN(cdaudio) failed or wrong device ID");
        return 0;
    }
    UINT dev = op.wDeviceID;

    MCI_SET_PARMS sp;
    memset(&sp, 0, sizeof(sp));
    sp.dwTimeFormat = MCI_FORMAT_TMSF;
    if (pMci(dev, MCI_SET, MCI_SET_TIME_FORMAT, (DWORD_PTR)&sp) != 0) {
        g3_log("DRY_RUN_FAIL: MCI_SET failed");
        return 0;
    }

    wchar_t track2[MAX_PATH];
    int has_track2 = g3_path_join(track2, MAX_PATH, cfg->music_dir, L"Track02.wav") &&
                     g3_file_exists(track2);

    MCI_STATUS_PARMS st;
    if (has_track2) {
        MCI_PLAY_PARMS pp;
        memset(&pp, 0, sizeof(pp));
        pp.dwFrom = 2;
        pp.dwTo = 3;
        if (pMci(dev, MCI_PLAY, MCI_FROM | MCI_TO, (DWORD_PTR)&pp) != 0) {
            g3_log("DRY_RUN_FAIL: MCI_PLAY failed");
            return 0;
        }

        memset(&st, 0, sizeof(st));
        st.dwItem = MCI_STATUS_MODE;
        if (pMci(dev, MCI_STATUS, MCI_STATUS_ITEM, (DWORD_PTR)&st) != 0 || st.dwReturn != MCI_MODE_PLAY) {
            g3_log("DRY_RUN_FAIL: expected MCI_MODE_PLAY, got %lu", (unsigned long)st.dwReturn);
            return 0;
        }

        Sleep(150);

        if (pMci(dev, MCI_PAUSE, 0, 0) != 0) {
            g3_log("DRY_RUN_FAIL: MCI_PAUSE failed");
            return 0;
        }
        memset(&st, 0, sizeof(st));
        st.dwItem = MCI_STATUS_MODE;
        if (pMci(dev, MCI_STATUS, MCI_STATUS_ITEM, (DWORD_PTR)&st) != 0 || st.dwReturn != MCI_MODE_PAUSE) {
            g3_log("DRY_RUN_FAIL: expected MCI_MODE_PAUSE, got %lu", (unsigned long)st.dwReturn);
            return 0;
        }

        if (pMci(dev, MCI_STOP, 0, 0) != 0) {
            g3_log("DRY_RUN_FAIL: MCI_STOP failed");
            return 0;
        }
        memset(&st, 0, sizeof(st));
        st.dwItem = MCI_STATUS_MODE;
        if (pMci(dev, MCI_STATUS, MCI_STATUS_ITEM, (DWORD_PTR)&st) != 0 || st.dwReturn != MCI_MODE_STOP) {
            g3_log("DRY_RUN_FAIL: expected MCI_MODE_STOP, got %lu", (unsigned long)st.dwReturn);
            return 0;
        }
    } else {
        memset(&st, 0, sizeof(st));
        st.dwItem = MCI_STATUS_MODE;
        if (pMci(dev, MCI_STATUS, MCI_STATUS_ITEM, (DWORD_PTR)&st) != 0 || st.dwReturn != MCI_MODE_STOP) {
            g3_log("DRY_RUN_FAIL: expected MCI_MODE_STOP (no Track02.wav), got %lu", (unsigned long)st.dwReturn);
            return 0;
        }
    }

    if (pMci(dev, MCI_CLOSE, 0, 0) != 0) {
        g3_log("DRY_RUN_FAIL: MCI_CLOSE failed");
        return 0;
    }

    g3_log(has_track2 ? "CDDA_DRY_RUN_OK" : "CDDA_DRY_RUN_OK (no Track02.wav)");
    return 1;
}

static int run_dry_run_self_test(HMODULE hAlpha, const G3Config *cfg, const G3HookContext *ctx) {
    int expected = 7 + (cfg->cdda_shim ? 1 : 0) + (cfg->locale_shim ? 13 : 0);
    if (ctx->patched_count != expected || ctx->missed_count != 0) {
        g3_log("DRY_RUN_FAIL: expected patched=%d missed=0, got patched=%d missed=%d",
               expected, ctx->patched_count, ctx->missed_count);
        return 0;
    }

    typedef LONG (WINAPI *RegOpenKeyExAFn)(HKEY, LPCSTR, DWORD, REGSAM, PHKEY);
    typedef LONG (WINAPI *RegQueryValueExAFn)(HKEY, LPCSTR, LPDWORD, LPDWORD, LPBYTE, LPDWORD);
    typedef LONG (WINAPI *RegCloseKeyFn)(HKEY);
    typedef UINT (WINAPI *GetDriveTypeAFn)(LPCSTR);
    typedef UINT (WINAPI *GetACPFn)(void);

    RegOpenKeyExAFn pOpen = (RegOpenKeyExAFn)g3_get_iat_entry(hAlpha, "ADVAPI32.dll", "RegOpenKeyExA");
    RegQueryValueExAFn pQuery = (RegQueryValueExAFn)g3_get_iat_entry(hAlpha, "ADVAPI32.dll", "RegQueryValueExA");
    RegCloseKeyFn pClose = (RegCloseKeyFn)g3_get_iat_entry(hAlpha, "ADVAPI32.dll", "RegCloseKey");
    GetDriveTypeAFn pDriveType = (GetDriveTypeAFn)g3_get_iat_entry(hAlpha, "KERNEL32.dll", "GetDriveTypeA");
    GetACPFn pGetACP = (GetACPFn)g3_get_iat_entry(hAlpha, "KERNEL32.dll", "GetACP");

    if (!pOpen || !pQuery || !pClose || !pDriveType || !pGetACP) {
        g3_log("DRY_RUN_FAIL: missing IAT entries during self-test");
        return 0;
    }

    const char ko_key[] = "SOFTWARE\\Softmax\\\xc3\xa2\xbc\xbc\xb1\xe2\xc0\xfc" "3";
    HKEY hKey = NULL;
    if (pOpen(HKEY_LOCAL_MACHINE, ko_key, 0, KEY_READ, &hKey) != ERROR_SUCCESS || !hKey) {
        g3_log("DRY_RUN_FAIL: RegOpenKeyExA virtualized key failed");
        return 0;
    }

    DWORD type = 0;
    unsigned char buf[32];
    DWORD sz = sizeof(buf);
    memset(buf, 0, sizeof(buf));
    if (pQuery(hKey, "CDRoot", NULL, &type, buf, &sz) != ERROR_SUCCESS ||
        type != REG_BINARY || sz != 4 ||
        (char)buf[0] != ctx->cd_drive_letter || buf[1] != ':' || buf[2] != '\\' || buf[3] != '\0') {
        g3_log("DRY_RUN_FAIL: RegQueryValueExA(CDRoot) returned unexpected value");
        pClose(hKey);
        return 0;
    }

    type = 0;
    sz = sizeof(buf);
    memset(buf, 0, sizeof(buf));
    DWORD expected_win = cfg->windowed ? 1u : 0u;
    if (pQuery(hKey, "AllowWindowMode", NULL, &type, buf, &sz) != ERROR_SUCCESS ||
        type != REG_BINARY || sz != 4 ||
        (DWORD)buf[0] != expected_win) {
        g3_log("DRY_RUN_FAIL: RegQueryValueExA(AllowWindowMode) returned unexpected value");
        pClose(hKey);
        return 0;
    }
    pClose(hKey);

    char root[4] = { ctx->cd_drive_letter, ':', '\\', '\0' };
    if (pDriveType(root) != DRIVE_CDROM) {
        g3_log("DRY_RUN_FAIL: GetDriveTypeA(%s) != DRIVE_CDROM", root);
        return 0;
    }

    if (cfg->locale_shim && pGetACP() != 949u) {
        g3_log("DRY_RUN_FAIL: GetACP() returned %u instead of 949", (unsigned)pGetACP());
        return 0;
    }

    if (cfg->cdda_shim && !run_cdda_dry_run(hAlpha, cfg)) {
        return 0;
    }

    g3_log("DRY_RUN_CHECKS_OK: patched=%d drive=%c: windowed=%d locale_shim=%d cdda_shim=%d",
           ctx->patched_count, ctx->cd_drive_letter, cfg->windowed, cfg->locale_shim, cfg->cdda_shim);
    return 1;
}

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE hPrev, LPSTR lpCmdLine, int nCmdShow) {
    (void)hInst;
    (void)hPrev;
    (void)lpCmdLine;
    (void)nCmdShow;

    wchar_t exe_dir[MAX_PATH];
    if (!get_exe_dir(exe_dir, MAX_PATH)) {
        show_error(L"Failed to determine executable directory.");
        return 1;
    }
    SetCurrentDirectoryW(exe_dir);

    G3Config cfg;
    g3_config_load(&cfg, exe_dir);

    int dry_run = 0;
    int argc = 0;
    LPWSTR *argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (argv) {
        for (int i = 1; i < argc; i++) {
            if (_wcsicmp(argv[i], L"--windowed") == 0) {
                cfg.windowed = 1;
            } else if (_wcsicmp(argv[i], L"--fullscreen") == 0) {
                cfg.windowed = 0;
            } else if (_wcsicmp(argv[i], L"--no-locale-shim") == 0) {
                cfg.locale_shim = 0;
            } else if (_wcsicmp(argv[i], L"--no-cdda-shim") == 0) {
                cfg.cdda_shim = 0;
            } else if (_wcsicmp(argv[i], L"--compat-layer") == 0) {
                cfg.compat_layer = G3_COMPAT_FORCE;
            } else if (_wcsicmp(argv[i], L"--debug-log") == 0) {
                cfg.debug_log = 1;
            } else if (_wcsicmp(argv[i], L"--dry-run-check") == 0) {
                dry_run = 1;
            } else if (_wcsicmp(argv[i], L"--disc-data") == 0 && i + 1 < argc) {
                g3_config_resolve_disc_data(&cfg, argv[++i]);
            }
        }
        LocalFree(argv);
    }

    int relaunch_rc = 0;
    if (maybe_relaunch_with_compat_layer(&cfg, &relaunch_rc)) {
        return relaunch_rc;
    }

    g3_log_init(cfg.log_path, cfg.debug_log);
    g3_log("G3Portable starting: windowed=%d locale_shim=%d cdda_shim=%d compat_layer=%d dry_run=%d",
           cfg.windowed, cfg.locale_shim, cfg.cdda_shim, cfg.compat_layer, dry_run);

    wchar_t marker[MAX_PATH];
    if (!g3_dir_exists(cfg.disc_data) ||
        !g3_path_join(marker, MAX_PATH, cfg.disc_data, L"G3CD_0") ||
        !g3_file_exists(marker)) {
        g3_log("ERROR: DiscData missing or lacks G3CD_0");
        if (!dry_run) {
            show_error(
                L"Unified disc data folder not found (missing G3CD_0).\n\n"
                L"Set DiscData in genesis3.ini or place merged disc data in G3Part1LocalCD."
            );
        }
        g3_log_close();
        return 1;
    }

    atexit(g3_cleanup_all);
    if (!mount_virtual_drive(cfg.disc_data)) {
        if (!dry_run) {
            show_error(L"Failed to mount temporary virtual CD drive (no free drive letter or DefineDosDevice failed).");
        }
        g3_cleanup_all();
        return 1;
    }

    if (cfg.cdda_shim) {
        if (!g3_cdda_init(cfg.music_dir, cfg.music_volume)) {
            g3_log("WARNING: built-in CD-DA failed to initialize; disabling cdda_shim");
            cfg.cdda_shim = 0;
        }
    }

    HMODULE hAlpha = LoadLibraryW(L"alpha.dll");
    if (!hAlpha) {
        DWORD err = GetLastError();
        g3_log("ERROR: LoadLibraryW(alpha.dll) failed err=%lu", (unsigned long)err);
        if (!dry_run) {
            wchar_t msg[256];
            _snwprintf(msg, 256, L"Failed to load alpha.dll (error %lu).", (unsigned long)err);
            show_error(msg);
        }
        g3_cleanup_all();
        return 1;
    }

    DoTheGameFn do_the_game = (DoTheGameFn)(void *)GetProcAddress(hAlpha, "_DoTheGame@4");
    if (!do_the_game) {
        g3_log("ERROR: _DoTheGame@4 export not found in alpha.dll");
        if (!dry_run) {
            show_error(L"alpha.dll does not export _DoTheGame@4.");
        }
        FreeLibrary(hAlpha);
        g3_cleanup_all();
        return 1;
    }

    G3HookContext hook_ctx;
    memset(&hook_ctx, 0, sizeof(hook_ctx));
    hook_ctx.cfg = &cfg;
    hook_ctx.cd_drive_letter = g_mounted_letter;
    hook_ctx.cd_root_str[0] = g_mounted_letter;
    hook_ctx.cd_root_str[1] = ':';
    hook_ctx.cd_root_str[2] = '\\';
    hook_ctx.cd_root_str[3] = '\0';
    hook_ctx.on_exit_cleanup = g3_cleanup_all;

    int hooks_ok = g3_install_hooks(hAlpha, &hook_ctx);
    if (!hooks_ok) {
        g3_log("WARNING: one or more IAT hooks missed");
    }

    if (dry_run) {
        int test_ok = run_dry_run_self_test(hAlpha, &cfg, &hook_ctx);
        char saved_letter = g_mounted_letter;
        FreeLibrary(hAlpha);
        g3_cdda_shutdown();
        unmount_virtual_drive();
        DWORD mask_after = GetLogicalDrives();
        DWORD bit = 1u << (unsigned)(saved_letter - 'A');
        if (test_ok && (mask_after & bit) != 0u) {
            g3_log("DRY_RUN_FAIL: drive %c: still present after unmount", saved_letter);
            test_ok = 0;
        }
        if (test_ok) {
            g3_log("DRY_RUN_PASS");
        }
        g_cleaned_up = 1;
        g3_log_close();
        return test_ok ? 0 : 2;
    }

    char cmd_buf[320];
    const char *base_args = cfg.windowed
        ? "/startjob:6 /startfile:0      "
        : "/startjob:6 /startfile:0 /full";
    if (cfg.extra_args[0]) {
        snprintf(cmd_buf, sizeof(cmd_buf), "%s %s", base_args, cfg.extra_args);
    } else {
        snprintf(cmd_buf, sizeof(cmd_buf), "%s", base_args);
    }
    g3_log("Calling _DoTheGame@4(\"%s\")", cmd_buf);
    int rc = do_the_game(cmd_buf);
    g3_log("_DoTheGame@4 returned %d", rc);

    FreeLibrary(hAlpha);
    g3_cleanup_all();
    return rc;
}

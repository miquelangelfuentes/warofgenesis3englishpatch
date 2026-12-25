#include "g3_hooks.h"
#include "g3_cdda.h"

#include <ctype.h>
#include <stdint.h>
#include <string.h>

#define G3_CP_KOREAN 949u

static const HKEY G3_HKEY_MAIN     = (HKEY)(uintptr_t)0x534F4654u;
static const HKEY G3_HKEY_SETTINGS = (HKEY)(uintptr_t)0x534F4655u;

/* Exact CP949 bytes for "창세기전3" */
static const char G3_KO_GAME_NAME[] = "\xc3\xa2\xbc\xbc\xb1\xe2\xc0\xfc" "3";

static G3HookContext *g_ctx = NULL;

/* Original ADVAPI32 pointers */
typedef LONG (WINAPI *RegOpenKeyExAFn)(HKEY, LPCSTR, DWORD, REGSAM, PHKEY);
typedef LONG (WINAPI *RegCreateKeyExAFn)(HKEY, LPCSTR, DWORD, LPSTR, DWORD, REGSAM, const LPSECURITY_ATTRIBUTES, PHKEY, LPDWORD);
typedef LONG (WINAPI *RegQueryValueExAFn)(HKEY, LPCSTR, LPDWORD, LPDWORD, LPBYTE, LPDWORD);
typedef LONG (WINAPI *RegSetValueExAFn)(HKEY, LPCSTR, DWORD, DWORD, const BYTE *, DWORD);
typedef LONG (WINAPI *RegCloseKeyFn)(HKEY);

static RegOpenKeyExAFn    orig_RegOpenKeyExA    = NULL;
static RegCreateKeyExAFn  orig_RegCreateKeyExA  = NULL;
static RegQueryValueExAFn orig_RegQueryValueExA = NULL;
static RegSetValueExAFn   orig_RegSetValueExA   = NULL;
static RegCloseKeyFn      orig_RegCloseKey      = NULL;

/* Original KERNEL32 pointers */
typedef UINT (WINAPI *GetDriveTypeAFn)(LPCSTR);
typedef VOID (WINAPI *ExitProcessFn)(UINT);
typedef UINT (WINAPI *GetACPFn)(void);
typedef BOOL (WINAPI *GetCPInfoFn)(UINT, LPCPINFO);
typedef int  (WINAPI *MultiByteToWideCharFn)(UINT, DWORD, LPCCH, int, LPWSTR, int);
typedef int  (WINAPI *WideCharToMultiByteFn)(UINT, DWORD, LPCWCH, int, LPSTR, int, LPCCH, LPBOOL);

static GetDriveTypeAFn       orig_GetDriveTypeA       = NULL;
static ExitProcessFn         orig_ExitProcess         = NULL;
static GetACPFn              orig_GetACP              = NULL;
static GetCPInfoFn           orig_GetCPInfo           = NULL;
static MultiByteToWideCharFn orig_MultiByteToWideChar = NULL;
static WideCharToMultiByteFn orig_WideCharToMultiByte = NULL;

/* Original WINMM pointers */
typedef DWORD (WINAPI *mciSendCommandAFn)(UINT, UINT, DWORD_PTR, DWORD_PTR);
static mciSendCommandAFn orig_mciSendCommandA = NULL;

/* Original GDI32 pointers */
typedef HFONT (WINAPI *CreateFontIndirectAFn)(const LOGFONTA *);
typedef BOOL  (WINAPI *TextOutAFn)(HDC, int, int, LPCSTR, int);
typedef BOOL  (WINAPI *ExtTextOutAFn)(HDC, int, int, UINT, const RECT *, LPCSTR, UINT, const INT *);
typedef BOOL  (WINAPI *GetTextExtentPoint32AFn)(HDC, LPCSTR, int, LPSIZE);

static CreateFontIndirectAFn    orig_CreateFontIndirectA    = NULL;
static TextOutAFn               orig_TextOutA               = NULL;
static ExtTextOutAFn            orig_ExtTextOutA            = NULL;
static GetTextExtentPoint32AFn  orig_GetTextExtentPoint32A  = NULL;

/* Original USER32 pointers */
typedef int  (WINAPI *DrawTextAFn)(HDC, LPCSTR, int, LPRECT, UINT);
typedef LONG (WINAPI *TabbedTextOutAFn)(HDC, int, int, LPCSTR, int, int, const INT *, int);
typedef HWND (WINAPI *CreateWindowExAFn)(DWORD, LPCSTR, LPCSTR, DWORD, int, int, int, int, HWND, HMENU, HINSTANCE, LPVOID);
typedef BOOL (WINAPI *SetWindowTextAFn)(HWND, LPCSTR);
typedef int  (WINAPI *MessageBoxAFn)(HWND, LPCSTR, LPCSTR, UINT);

static DrawTextAFn       orig_DrawTextA       = NULL;
static TabbedTextOutAFn  orig_TabbedTextOutA  = NULL;
static CreateWindowExAFn orig_CreateWindowExA = NULL;
static SetWindowTextAFn  orig_SetWindowTextA  = NULL;
static MessageBoxAFn     orig_MessageBoxA     = NULL;

/* ---------- PE32 IAT helpers ---------- */

static IMAGE_IMPORT_DESCRIPTOR *get_import_dir(HMODULE module) {
    if (!module) {
        return NULL;
    }
    BYTE *base = (BYTE *)module;
    const IMAGE_DOS_HEADER *dos = (const IMAGE_DOS_HEADER *)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) {
        return NULL;
    }
    const IMAGE_NT_HEADERS32 *nt = (const IMAGE_NT_HEADERS32 *)(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE || nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC) {
        return NULL;
    }
    const IMAGE_DATA_DIRECTORY *dir = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!dir->VirtualAddress || !dir->Size) {
        return NULL;
    }
    return (IMAGE_IMPORT_DESCRIPTOR *)(base + dir->VirtualAddress);
}

static IMAGE_THUNK_DATA32 *find_iat_slot(HMODULE module, const char *dll_name, const char *func_name) {
    BYTE *base = (BYTE *)module;
    IMAGE_IMPORT_DESCRIPTOR *imp = get_import_dir(module);
    if (!imp) {
        return NULL;
    }
    for (; imp->Name != 0; imp++) {
        const char *cur_dll = (const char *)(base + imp->Name);
        if (_stricmp(cur_dll, dll_name) != 0) {
            continue;
        }
        IMAGE_THUNK_DATA32 *orig_thunk = (IMAGE_THUNK_DATA32 *)(base + (imp->OriginalFirstThunk ? imp->OriginalFirstThunk : imp->FirstThunk));
        IMAGE_THUNK_DATA32 *iat_thunk = (IMAGE_THUNK_DATA32 *)(base + imp->FirstThunk);
        for (; orig_thunk->u1.AddressOfData != 0; orig_thunk++, iat_thunk++) {
            if (IMAGE_SNAP_BY_ORDINAL32(orig_thunk->u1.Ordinal)) {
                continue;
            }
            const IMAGE_IMPORT_BY_NAME *ibn = (const IMAGE_IMPORT_BY_NAME *)(base + orig_thunk->u1.AddressOfData);
            if (strcmp((const char *)ibn->Name, func_name) == 0) {
                return iat_thunk;
            }
        }
    }
    return NULL;
}

void *g3_get_iat_entry(HMODULE module, const char *dll_name, const char *func_name) {
    IMAGE_THUNK_DATA32 *slot = find_iat_slot(module, dll_name, func_name);
    if (!slot) {
        return NULL;
    }
    return (void *)(uintptr_t)slot->u1.Function;
}

int g3_patch_iat(
    HMODULE module,
    const char *dll_name,
    const char *func_name,
    void *hook_fn,
    void **orig_out
) {
    IMAGE_THUNK_DATA32 *slot = find_iat_slot(module, dll_name, func_name);
    if (!slot) {
        return 0;
    }
    DWORD old_prot = 0;
    if (!VirtualProtect(&slot->u1.Function, sizeof(DWORD), PAGE_READWRITE, &old_prot)) {
        return 0;
    }
    if (orig_out && !*orig_out) {
        *orig_out = (void *)(uintptr_t)slot->u1.Function;
    }
    slot->u1.Function = (DWORD)(uintptr_t)hook_fn;
    DWORD dummy = 0;
    VirtualProtect(&slot->u1.Function, sizeof(DWORD), old_prot, &dummy);
    return 1;
}

/* ---------- CP949 -> UTF-16 helper ---------- */

static const wchar_t *cp949_to_utf16(
    const char *src,
    int src_len,
    wchar_t *stack_buf,
    int stack_cap,
    wchar_t **heap_out,
    int *out_len
) {
    *heap_out = NULL;
    *out_len = 0;
    if (!src) {
        return NULL;
    }
    MultiByteToWideCharFn conv = orig_MultiByteToWideChar ? orig_MultiByteToWideChar : MultiByteToWideChar;
    if (src_len == 0) {
        stack_buf[0] = L'\0';
        return stack_buf;
    }
    int needed = conv(G3_CP_KOREAN, 0, src, src_len, NULL, 0);
    if (needed <= 0) {
        return NULL;
    }
    int alloc_count = (src_len == -1) ? needed : (needed + 1);
    wchar_t *dst = stack_buf;
    if (alloc_count > stack_cap) {
        dst = (wchar_t *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)alloc_count * sizeof(wchar_t));
        if (!dst) {
            return NULL;
        }
        *heap_out = dst;
    }
    int written = conv(G3_CP_KOREAN, 0, src, src_len, dst, needed);
    if (written <= 0) {
        if (*heap_out) {
            HeapFree(GetProcessHeap(), 0, *heap_out);
            *heap_out = NULL;
        }
        return NULL;
    }
    if (src_len != -1) {
        dst[written] = L'\0';
        *out_len = written;
    } else {
        *out_len = written > 0 ? (written - 1) : 0;
    }
    return dst;
}

static void free_utf16(wchar_t *heap_ptr) {
    if (heap_ptr) {
        HeapFree(GetProcessHeap(), 0, heap_ptr);
    }
}

/* ---------- ADVAPI32 registry virtualization hooks ---------- */

static HKEY match_g3_reg_key(LPCSTR lpSubKey) {
    static const char kPrefix[] = "SOFTWARE\\Softmax\\";
    static const size_t kPrefixLen = sizeof(kPrefix) - 1;
    if (!lpSubKey) {
        return NULL;
    }
    if (_strnicmp(lpSubKey, kPrefix, kPrefixLen) != 0) {
        return NULL;
    }
    const char *suffix = lpSubKey + kPrefixLen;
    if (strcmp(suffix, G3_KO_GAME_NAME) == 0) {
        return G3_HKEY_MAIN;
    }
    if (_stricmp(suffix, "Genesis3\\Settings") == 0) {
        return G3_HKEY_SETTINGS;
    }
    return NULL;
}

static int is_g3_hkey(HKEY hKey) {
    return (hKey == G3_HKEY_MAIN) || (hKey == G3_HKEY_SETTINGS);
}

static LONG WINAPI hook_RegOpenKeyExA(
    HKEY hKey,
    LPCSTR lpSubKey,
    DWORD ulOptions,
    REGSAM samDesired,
    PHKEY phkResult
) {
    HKEY sentinel = match_g3_reg_key(lpSubKey);
    if (sentinel) {
        if (phkResult) {
            *phkResult = sentinel;
        }
        g3_log("RegOpenKeyExA virtualized -> %s",
               sentinel == G3_HKEY_MAIN ? "MAIN" : "SETTINGS");
        return ERROR_SUCCESS;
    }
    return orig_RegOpenKeyExA(hKey, lpSubKey, ulOptions, samDesired, phkResult);
}

static LONG WINAPI hook_RegCreateKeyExA(
    HKEY hKey,
    LPCSTR lpSubKey,
    DWORD Reserved,
    LPSTR lpClass,
    DWORD dwOptions,
    REGSAM samDesired,
    const LPSECURITY_ATTRIBUTES lpSecurityAttributes,
    PHKEY phkResult,
    LPDWORD lpdwDisposition
) {
    HKEY sentinel = match_g3_reg_key(lpSubKey);
    if (sentinel) {
        if (phkResult) {
            *phkResult = sentinel;
        }
        if (lpdwDisposition) {
            *lpdwDisposition = REG_OPENED_EXISTING_KEY;
        }
        g3_log("RegCreateKeyExA virtualized -> %s",
               sentinel == G3_HKEY_MAIN ? "MAIN" : "SETTINGS");
        return ERROR_SUCCESS;
    }
    return orig_RegCreateKeyExA(
        hKey, lpSubKey, Reserved, lpClass, dwOptions, samDesired,
        lpSecurityAttributes, phkResult, lpdwDisposition
    );
}

static LONG serve_fixed_binary(
    LPDWORD lpType,
    LPBYTE lpData,
    LPDWORD lpcbData,
    const unsigned char *bytes,
    DWORD len
) {
    if (lpType) {
        *lpType = REG_BINARY;
    }
    if (!lpcbData) {
        return ERROR_SUCCESS;
    }
    if (!lpData) {
        *lpcbData = len;
        return ERROR_SUCCESS;
    }
    if (*lpcbData < len) {
        *lpcbData = len;
        return ERROR_MORE_DATA;
    }
    memcpy(lpData, bytes, len);
    *lpcbData = len;
    return ERROR_SUCCESS;
}

static LONG WINAPI hook_RegQueryValueExA(
    HKEY hKey,
    LPCSTR lpValueName,
    LPDWORD lpReserved,
    LPDWORD lpType,
    LPBYTE lpData,
    LPDWORD lpcbData
) {
    if (!is_g3_hkey(hKey) || !g_ctx) {
        return orig_RegQueryValueExA(hKey, lpValueName, lpReserved, lpType, lpData, lpcbData);
    }
    if (lpValueName && _stricmp(lpValueName, "CDRoot") == 0) {
        unsigned char bytes[4];
        bytes[0] = (unsigned char)g_ctx->cd_drive_letter;
        bytes[1] = ':';
        bytes[2] = '\\';
        bytes[3] = '\0';
        g3_log("RegQueryValueExA(CDRoot) -> \"%c:\\\"", g_ctx->cd_drive_letter);
        return serve_fixed_binary(lpType, lpData, lpcbData, bytes, 4);
    }
    if (lpValueName && _stricmp(lpValueName, "AllowWindowMode") == 0) {
        DWORD val = g_ctx->cfg->windowed ? 1u : 0u;
        unsigned char bytes[4];
        bytes[0] = (unsigned char)(val & 0xFFu);
        bytes[1] = (unsigned char)((val >> 8) & 0xFFu);
        bytes[2] = (unsigned char)((val >> 16) & 0xFFu);
        bytes[3] = (unsigned char)((val >> 24) & 0xFFu);
        g3_log("RegQueryValueExA(AllowWindowMode) -> %u", (unsigned)val);
        return serve_fixed_binary(lpType, lpData, lpcbData, bytes, 4);
    }
    const wchar_t *section = (hKey == G3_HKEY_MAIN) ? L"Main" : L"Settings";
    int rc = g3_ini_read_binary(g_ctx->cfg->ini_path, section, lpValueName, lpData, lpcbData);
    if (rc == 1) {
        if (lpType) {
            *lpType = REG_BINARY;
        }
        return ERROR_SUCCESS;
    }
    if (rc == -1) {
        if (lpType) {
            *lpType = REG_BINARY;
        }
        return ERROR_MORE_DATA;
    }

    /* Portable first-run defaults for [Main] when genesis3.ini has none saved yet */
    if (hKey == G3_HKEY_MAIN && lpValueName) {
        static const unsigned char kDDevice[16] = {
            0xe0, 0x3d, 0xe6, 0x84, 0xaa, 0x46, 0xcf, 0x11,
            0x81, 0x6f, 0x00, 0x00, 0xc0, 0x20, 0x15, 0x6e
        };
        static const unsigned char kZero4[4]     = { 0x00, 0x00, 0x00, 0x00 };
        static const unsigned char kOne4[4]      = { 0x01, 0x00, 0x00, 0x00 };
        static const unsigned char kWidth640[4]  = { 0x80, 0x02, 0x00, 0x00 };
        static const unsigned char kHeight480[4] = { 0xe0, 0x01, 0x00, 0x00 };
        static const unsigned char kVol127[4]    = { 0x7f, 0x00, 0x00, 0x00 };
        static const unsigned char kVol112[4]    = { 0x70, 0x00, 0x00, 0x00 };

        const unsigned char *def_bytes = NULL;
        DWORD def_len = 0;
        if (_stricmp(lpValueName, "DDevice") == 0) {
            def_bytes = kDDevice; def_len = 16;
        } else if (_stricmp(lpValueName, "pDDriver") == 0) {
            def_bytes = kZero4; def_len = 4;
        } else if (_stricmp(lpValueName, "Use3D") == 0 ||
                   _stricmp(lpValueName, "3DHardware") == 0 ||
                   _stricmp(lpValueName, "CDBGMON") == 0) {
            def_bytes = kOne4; def_len = 4;
        } else if (_stricmp(lpValueName, "DxWidth") == 0) {
            def_bytes = kWidth640; def_len = 4;
        } else if (_stricmp(lpValueName, "DxHeight") == 0) {
            def_bytes = kHeight480; def_len = 4;
        } else if (_stricmp(lpValueName, "SefMain") == 0 ||
                   _stricmp(lpValueName, "BGMMain") == 0) {
            def_bytes = kVol127; def_len = 4;
        } else if (_stricmp(lpValueName, "VoiceVol") == 0) {
            def_bytes = kVol112; def_len = 4;
        }
        if (def_bytes) {
            g3_log("RegQueryValueExA(%s) -> portable default (%luB)", lpValueName, (unsigned long)def_len);
            return serve_fixed_binary(lpType, lpData, lpcbData, def_bytes, def_len);
        }
    }

    g3_log("RegQueryValueExA(%s) -> NOT_FOUND", lpValueName ? lpValueName : "(null)");
    return ERROR_FILE_NOT_FOUND;
}

static LONG WINAPI hook_RegSetValueExA(
    HKEY hKey,
    LPCSTR lpValueName,
    DWORD Reserved,
    DWORD dwType,
    const BYTE *lpData,
    DWORD cbData
) {
    if (!is_g3_hkey(hKey) || !g_ctx) {
        return orig_RegSetValueExA(hKey, lpValueName, Reserved, dwType, lpData, cbData);
    }
    if (lpValueName && (_stricmp(lpValueName, "CDRoot") == 0 ||
                        _stricmp(lpValueName, "AllowWindowMode") == 0)) {
        return ERROR_SUCCESS;
    }
    if (lpValueName && _stricmp(lpValueName, "BGMMain") == 0 && lpData && cbData >= 4) {
        g3_cdda_set_bgm_gain((int)lpData[0]);
    }
    const wchar_t *section = (hKey == G3_HKEY_MAIN) ? L"Main" : L"Settings";
    g3_ini_write_binary(g_ctx->cfg->ini_path, section, lpValueName, lpData, cbData);
    return ERROR_SUCCESS;
}

static LONG WINAPI hook_RegCloseKey(HKEY hKey) {
    if (is_g3_hkey(hKey)) {
        return ERROR_SUCCESS;
    }
    return orig_RegCloseKey(hKey);
}

/* ---------- KERNEL32 drive & locale hooks ---------- */

static UINT WINAPI hook_GetDriveTypeA(LPCSTR lpRootPathName) {
    if (g_ctx && lpRootPathName && lpRootPathName[0] && lpRootPathName[1] == ':') {
        if (toupper((unsigned char)lpRootPathName[0]) == g_ctx->cd_drive_letter) {
            return DRIVE_CDROM;
        }
    }
    return orig_GetDriveTypeA(lpRootPathName);
}

static VOID WINAPI hook_ExitProcess(UINT uExitCode) {
    g3_log("alpha.dll called ExitProcess(%u); running cleanup", (unsigned)uExitCode);
    if (g_ctx && g_ctx->on_exit_cleanup) {
        g_ctx->on_exit_cleanup();
    }
    orig_ExitProcess(uExitCode);
}

static DWORD WINAPI hook_mciSendCommandA(
    UINT dev_id,
    UINT msg,
    DWORD_PTR flags,
    DWORD_PTR param
) {
    int handled = 0;
    DWORD res = g3_cdda_mci_command(dev_id, msg, flags, param, &handled);
    if (handled) {
        return res;
    }
    return orig_mciSendCommandA(dev_id, msg, flags, param);
}

static UINT WINAPI hook_GetACP(void) {
    return G3_CP_KOREAN;
}

static UINT remap_cp(UINT cp) {
    if (cp == CP_ACP || cp == CP_THREAD_ACP) {
        return G3_CP_KOREAN;
    }
    return cp;
}

static BOOL WINAPI hook_GetCPInfo(UINT cp, LPCPINFO info) {
    return orig_GetCPInfo(remap_cp(cp), info);
}

static int WINAPI hook_MultiByteToWideChar(
    UINT cp,
    DWORD flags,
    LPCCH src,
    int src_len,
    LPWSTR dst,
    int dst_len
) {
    return orig_MultiByteToWideChar(remap_cp(cp), flags, src, src_len, dst, dst_len);
}

static int WINAPI hook_WideCharToMultiByte(
    UINT cp,
    DWORD flags,
    LPCWCH src,
    int src_len,
    LPSTR dst,
    int dst_len,
    LPCCH def_char,
    LPBOOL used_def
) {
    return orig_WideCharToMultiByte(remap_cp(cp), flags, src, src_len, dst, dst_len, def_char, used_def);
}

/* ---------- GDI32 font & text hooks ---------- */

static HFONT WINAPI hook_CreateFontIndirectA(const LOGFONTA *lplf) {
    if (!lplf) {
        return orig_CreateFontIndirectA(lplf);
    }
    LOGFONTW lfw;
    memset(&lfw, 0, sizeof(lfw));
    lfw.lfHeight         = lplf->lfHeight;
    lfw.lfWidth          = lplf->lfWidth;
    lfw.lfEscapement     = lplf->lfEscapement;
    lfw.lfOrientation    = lplf->lfOrientation;
    lfw.lfWeight         = lplf->lfWeight;
    lfw.lfItalic         = lplf->lfItalic;
    lfw.lfUnderline      = lplf->lfUnderline;
    lfw.lfStrikeOut      = lplf->lfStrikeOut;
    lfw.lfCharSet        = lplf->lfCharSet;
    lfw.lfOutPrecision   = lplf->lfOutPrecision;
    lfw.lfClipPrecision  = lplf->lfClipPrecision;
    lfw.lfQuality        = lplf->lfQuality;
    lfw.lfPitchAndFamily = lplf->lfPitchAndFamily;

    int has_high = 0;
    for (int i = 0; i < LF_FACESIZE && lplf->lfFaceName[i] != '\0'; i++) {
        if ((unsigned char)lplf->lfFaceName[i] >= 0x80u) {
            has_high = 1;
            break;
        }
    }
    if (has_high && (lfw.lfCharSet == ANSI_CHARSET || lfw.lfCharSet == DEFAULT_CHARSET)) {
        lfw.lfCharSet = HANGEUL_CHARSET;
    }

    MultiByteToWideCharFn conv = orig_MultiByteToWideChar ? orig_MultiByteToWideChar : MultiByteToWideChar;
    int n = conv(G3_CP_KOREAN, 0, lplf->lfFaceName, -1, lfw.lfFaceName, LF_FACESIZE);
    if (n <= 0) {
        return orig_CreateFontIndirectA(lplf);
    }
    lfw.lfFaceName[LF_FACESIZE - 1] = L'\0';
    return CreateFontIndirectW(&lfw);
}

static BOOL WINAPI hook_TextOutA(HDC hdc, int x, int y, LPCSTR s, int c) {
    if (!s || c <= 0) {
        return orig_TextOutA(hdc, x, y, s, c);
    }
    wchar_t stack_buf[512];
    wchar_t *heap_buf = NULL;
    int wlen = 0;
    const wchar_t *ws = cp949_to_utf16(s, c, stack_buf, 512, &heap_buf, &wlen);
    if (!ws) {
        return orig_TextOutA(hdc, x, y, s, c);
    }
    BOOL ok = TextOutW(hdc, x, y, ws, wlen);
    free_utf16(heap_buf);
    return ok;
}

static BOOL WINAPI hook_ExtTextOutA(
    HDC hdc,
    int x,
    int y,
    UINT opts,
    const RECT *lprc,
    LPCSTR s,
    UINT c,
    const INT *lpDx
) {
    if (!s || c == 0 || (opts & ETO_GLYPH_INDEX)) {
        return orig_ExtTextOutA(hdc, x, y, opts, lprc, s, c, lpDx);
    }
    wchar_t stack_buf[512];
    wchar_t *heap_buf = NULL;
    int wlen = 0;
    const wchar_t *ws = cp949_to_utf16(s, (int)c, stack_buf, 512, &heap_buf, &wlen);
    if (!ws) {
        return orig_ExtTextOutA(hdc, x, y, opts, lprc, s, c, lpDx);
    }
    const INT *dx = (lpDx && wlen == (int)c) ? lpDx : NULL;
    BOOL ok = ExtTextOutW(hdc, x, y, opts, lprc, ws, (UINT)wlen, dx);
    free_utf16(heap_buf);
    return ok;
}

static BOOL WINAPI hook_GetTextExtentPoint32A(HDC hdc, LPCSTR s, int c, LPSIZE psizl) {
    if (!s || c <= 0) {
        return orig_GetTextExtentPoint32A(hdc, s, c, psizl);
    }
    wchar_t stack_buf[512];
    wchar_t *heap_buf = NULL;
    int wlen = 0;
    const wchar_t *ws = cp949_to_utf16(s, c, stack_buf, 512, &heap_buf, &wlen);
    if (!ws) {
        return orig_GetTextExtentPoint32A(hdc, s, c, psizl);
    }
    BOOL ok = GetTextExtentPoint32W(hdc, ws, wlen, psizl);
    free_utf16(heap_buf);
    return ok;
}

/* ---------- USER32 window & text hooks ---------- */

static int WINAPI hook_DrawTextA(HDC hdc, LPCSTR s, int c, LPRECT lprc, UINT fmt) {
    if (!s || (fmt & DT_MODIFYSTRING)) {
        return orig_DrawTextA(hdc, s, c, lprc, fmt);
    }
    wchar_t stack_buf[512];
    wchar_t *heap_buf = NULL;
    int wlen = 0;
    const wchar_t *ws = cp949_to_utf16(s, c, stack_buf, 512, &heap_buf, &wlen);
    if (!ws) {
        return orig_DrawTextA(hdc, s, c, lprc, fmt);
    }
    int res = DrawTextW(hdc, ws, (c == -1) ? -1 : wlen, lprc, fmt);
    free_utf16(heap_buf);
    return res;
}

static LONG WINAPI hook_TabbedTextOutA(
    HDC hdc,
    int x,
    int y,
    LPCSTR s,
    int c,
    int nTabs,
    const INT *pTabs,
    int nOrigin
) {
    if (!s || c <= 0) {
        return orig_TabbedTextOutA(hdc, x, y, s, c, nTabs, pTabs, nOrigin);
    }
    wchar_t stack_buf[512];
    wchar_t *heap_buf = NULL;
    int wlen = 0;
    const wchar_t *ws = cp949_to_utf16(s, c, stack_buf, 512, &heap_buf, &wlen);
    if (!ws) {
        return orig_TabbedTextOutA(hdc, x, y, s, c, nTabs, pTabs, nOrigin);
    }
    LONG res = TabbedTextOutW(hdc, x, y, ws, wlen, nTabs, pTabs, nOrigin);
    free_utf16(heap_buf);
    return res;
}

static HWND WINAPI hook_CreateWindowExA(
    DWORD exStyle,
    LPCSTR cls,
    LPCSTR title,
    DWORD style,
    int x,
    int y,
    int w,
    int h,
    HWND parent,
    HMENU menu,
    HINSTANCE inst,
    LPVOID param
) {
    wchar_t cls_stack[256];
    wchar_t *cls_heap = NULL;
    int cls_len = 0;
    LPCWSTR wcls = NULL;
    if (((uintptr_t)cls >> 16) == 0) {
        /* 16-bit window class ATOM — pass straight through */
        wcls = (LPCWSTR)cls;
    } else {
        wcls = cp949_to_utf16(cls, -1, cls_stack, 256, &cls_heap, &cls_len);
        if (!wcls) {
            return orig_CreateWindowExA(exStyle, cls, title, style, x, y, w, h, parent, menu, inst, param);
        }
    }

    wchar_t title_stack[512];
    wchar_t *title_heap = NULL;
    int title_len = 0;
    LPCWSTR wtitle = NULL;
    if (title) {
        wtitle = cp949_to_utf16(title, -1, title_stack, 512, &title_heap, &title_len);
    }

    HWND hwnd = CreateWindowExW(exStyle, wcls, wtitle, style, x, y, w, h, parent, menu, inst, param);
    free_utf16(cls_heap);
    free_utf16(title_heap);
    return hwnd;
}

static BOOL WINAPI hook_SetWindowTextA(HWND hWnd, LPCSTR s) {
    if (!s) {
        return SetWindowTextW(hWnd, NULL);
    }
    wchar_t stack_buf[512];
    wchar_t *heap_buf = NULL;
    int wlen = 0;
    const wchar_t *ws = cp949_to_utf16(s, -1, stack_buf, 512, &heap_buf, &wlen);
    if (!ws) {
        return orig_SetWindowTextA(hWnd, s);
    }
    BOOL ok = SetWindowTextW(hWnd, ws);
    free_utf16(heap_buf);
    return ok;
}

static int WINAPI hook_MessageBoxA(HWND hWnd, LPCSTR text, LPCSTR cap, UINT type) {
    wchar_t t_stack[512];
    wchar_t *t_heap = NULL;
    int t_len = 0;
    const wchar_t *wt = text ? cp949_to_utf16(text, -1, t_stack, 512, &t_heap, &t_len) : NULL;

    wchar_t c_stack[256];
    wchar_t *c_heap = NULL;
    int c_len = 0;
    const wchar_t *wc = cap ? cp949_to_utf16(cap, -1, c_stack, 256, &c_heap, &c_len) : NULL;

    int res = MessageBoxW(hWnd, wt, wc, type);
    free_utf16(t_heap);
    free_utf16(c_heap);
    return res;
}

/* ---------- Hook installer ---------- */

static void install_one(
    HMODULE hAlpha,
    G3HookContext *ctx,
    const char *dll,
    const char *fn,
    void *hook,
    void **orig_out
) {
    if (g3_patch_iat(hAlpha, dll, fn, hook, orig_out)) {
        ctx->patched_count++;
    } else {
        ctx->missed_count++;
        g3_log("MISS IAT hook: %s!%s", dll, fn);
    }
}

int g3_install_hooks(HMODULE hAlpha, G3HookContext *ctx) {
    g_ctx = ctx;
    ctx->patched_count = 0;
    ctx->missed_count = 0;

    /* 1. Registry virtualization (5 hooks) */
    install_one(hAlpha, ctx, "ADVAPI32.dll", "RegOpenKeyExA",    (void *)hook_RegOpenKeyExA,    (void **)&orig_RegOpenKeyExA);
    install_one(hAlpha, ctx, "ADVAPI32.dll", "RegCreateKeyExA",  (void *)hook_RegCreateKeyExA,  (void **)&orig_RegCreateKeyExA);
    install_one(hAlpha, ctx, "ADVAPI32.dll", "RegQueryValueExA", (void *)hook_RegQueryValueExA, (void **)&orig_RegQueryValueExA);
    install_one(hAlpha, ctx, "ADVAPI32.dll", "RegSetValueExA",   (void *)hook_RegSetValueExA,   (void **)&orig_RegSetValueExA);
    install_one(hAlpha, ctx, "ADVAPI32.dll", "RegCloseKey",      (void *)hook_RegCloseKey,      (void **)&orig_RegCloseKey);

    /* 2. Virtual CD-ROM drive type & safe exit cleanup (2 hooks) */
    install_one(hAlpha, ctx, "KERNEL32.dll", "GetDriveTypeA",    (void *)hook_GetDriveTypeA,    (void **)&orig_GetDriveTypeA);
    install_one(hAlpha, ctx, "KERNEL32.dll", "ExitProcess",      (void *)hook_ExitProcess,      (void **)&orig_ExitProcess);

    /* 3. Built-in CD-DA MCI player (1 hook) */
    if (ctx->cfg->cdda_shim) {
        install_one(hAlpha, ctx, "WINMM.dll", "mciSendCommandA", (void *)hook_mciSendCommandA, (void **)&orig_mciSendCommandA);
    }

    /* 4. Built-in CP949 Locale Emulator bypass (13 hooks) */
    if (ctx->cfg->locale_shim) {
        install_one(hAlpha, ctx, "KERNEL32.dll", "GetACP",                (void *)hook_GetACP,                (void **)&orig_GetACP);
        install_one(hAlpha, ctx, "KERNEL32.dll", "GetCPInfo",             (void *)hook_GetCPInfo,             (void **)&orig_GetCPInfo);
        install_one(hAlpha, ctx, "KERNEL32.dll", "MultiByteToWideChar",   (void *)hook_MultiByteToWideChar,   (void **)&orig_MultiByteToWideChar);
        install_one(hAlpha, ctx, "KERNEL32.dll", "WideCharToMultiByte",   (void *)hook_WideCharToMultiByte,   (void **)&orig_WideCharToMultiByte);

        install_one(hAlpha, ctx, "GDI32.dll", "CreateFontIndirectA",      (void *)hook_CreateFontIndirectA,   (void **)&orig_CreateFontIndirectA);
        install_one(hAlpha, ctx, "GDI32.dll", "TextOutA",                 (void *)hook_TextOutA,              (void **)&orig_TextOutA);
        install_one(hAlpha, ctx, "GDI32.dll", "ExtTextOutA",              (void *)hook_ExtTextOutA,           (void **)&orig_ExtTextOutA);
        install_one(hAlpha, ctx, "GDI32.dll", "GetTextExtentPoint32A",    (void *)hook_GetTextExtentPoint32A, (void **)&orig_GetTextExtentPoint32A);

        install_one(hAlpha, ctx, "USER32.dll", "DrawTextA",               (void *)hook_DrawTextA,             (void **)&orig_DrawTextA);
        install_one(hAlpha, ctx, "USER32.dll", "TabbedTextOutA",          (void *)hook_TabbedTextOutA,        (void **)&orig_TabbedTextOutA);
        install_one(hAlpha, ctx, "USER32.dll", "CreateWindowExA",         (void *)hook_CreateWindowExA,       (void **)&orig_CreateWindowExA);
        install_one(hAlpha, ctx, "USER32.dll", "SetWindowTextA",          (void *)hook_SetWindowTextA,        (void **)&orig_SetWindowTextA);
        install_one(hAlpha, ctx, "USER32.dll", "MessageBoxA",             (void *)hook_MessageBoxA,           (void **)&orig_MessageBoxA);
    }

    g3_log("IAT hooks installed: patched=%d missed=%d (locale_shim=%d cdda_shim=%d)",
           ctx->patched_count, ctx->missed_count, ctx->cfg->locale_shim, ctx->cfg->cdda_shim);
    return (ctx->missed_count == 0) ? 1 : 0;
}

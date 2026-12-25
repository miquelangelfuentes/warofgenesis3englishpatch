#include "g3_config.h"

#include <ctype.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

static HANDLE g_log_handle = INVALID_HANDLE_VALUE;
static int g_log_enabled = 0;

void g3_log_init(const wchar_t *log_path, int enabled) {
    g3_log_close();
    g_log_enabled = enabled;
    if (!enabled || !log_path || !log_path[0]) {
        return;
    }
    g_log_handle = CreateFileW(
        log_path,
        GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        NULL,
        CREATE_ALWAYS,
        FILE_ATTRIBUTE_NORMAL,
        NULL
    );
    if (g_log_handle == INVALID_HANDLE_VALUE) {
        g_log_enabled = 0;
    }
}

void g3_log(const char *fmt, ...) {
    if (!g_log_enabled || g_log_handle == INVALID_HANDLE_VALUE) {
        return;
    }
    char line[1024];
    SYSTEMTIME st;
    GetLocalTime(&st);
    int prefix = snprintf(
        line,
        sizeof(line),
        "[%04u-%02u-%02u %02u:%02u:%02u.%03u] ",
        (unsigned)st.wYear,
        (unsigned)st.wMonth,
        (unsigned)st.wDay,
        (unsigned)st.wHour,
        (unsigned)st.wMinute,
        (unsigned)st.wSecond,
        (unsigned)st.wMilliseconds
    );
    if (prefix < 0) {
        prefix = 0;
    }
    va_list ap;
    va_start(ap, fmt);
    int body = vsnprintf(
        line + prefix,
        sizeof(line) - (size_t)prefix - 2,
        fmt,
        ap
    );
    va_end(ap);
    if (body < 0) {
        body = 0;
    }
    size_t total = (size_t)prefix + (size_t)body;
    if (total > sizeof(line) - 2) {
        total = sizeof(line) - 2;
    }
    line[total++] = '\r';
    line[total++] = '\n';
    DWORD written = 0;
    WriteFile(g_log_handle, line, (DWORD)total, &written, NULL);
    FlushFileBuffers(g_log_handle);
}

void g3_log_close(void) {
    if (g_log_handle != INVALID_HANDLE_VALUE) {
        CloseHandle(g_log_handle);
        g_log_handle = INVALID_HANDLE_VALUE;
    }
    g_log_enabled = 0;
}

int g3_path_join(wchar_t *out, size_t cap, const wchar_t *dir, const wchar_t *leaf) {
    if (!out || cap == 0 || !dir || !leaf) {
        return 0;
    }
    size_t dlen = wcslen(dir);
    int need_sep = (dlen > 0 && dir[dlen - 1] != L'\\' && dir[dlen - 1] != L'/');
    int n = _snwprintf(out, cap, need_sep ? L"%s\\%s" : L"%s%s", dir, leaf);
    if (n < 0 || (size_t)n >= cap) {
        out[cap - 1] = L'\0';
        return 0;
    }
    return 1;
}

int g3_file_exists(const wchar_t *path) {
    DWORD attr = GetFileAttributesW(path);
    return (attr != INVALID_FILE_ATTRIBUTES) && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

int g3_dir_exists(const wchar_t *path) {
    DWORD attr = GetFileAttributesW(path);
    return (attr != INVALID_FILE_ATTRIBUTES) && (attr & FILE_ATTRIBUTE_DIRECTORY);
}

static int has_g3cd0_marker(const wchar_t *dir) {
    wchar_t marker[MAX_PATH];
    if (!dir || !dir[0]) {
        return 0;
    }
    if (!g3_path_join(marker, MAX_PATH, dir, L"G3CD_0")) {
        return 0;
    }
    return g3_file_exists(marker);
}

static int resolve_relative_to_exe(wchar_t *out, size_t cap, const wchar_t *exe_dir, const wchar_t *raw) {
    wchar_t combined[MAX_PATH];
    if (!raw || !raw[0]) {
        out[0] = L'\0';
        return 0;
    }
    int is_abs = 0;
    if ((raw[0] && raw[1] == L':') || (raw[0] == L'\\' && raw[1] == L'\\')) {
        is_abs = 1;
    }
    if (is_abs) {
        wcsncpy(combined, raw, MAX_PATH - 1);
        combined[MAX_PATH - 1] = L'\0';
    } else {
        if (!g3_path_join(combined, MAX_PATH, exe_dir, raw)) {
            return 0;
        }
    }
    DWORD len = GetFullPathNameW(combined, (DWORD)cap, out, NULL);
    if (len == 0 || len >= cap) {
        out[0] = L'\0';
        return 0;
    }
    /* Strip trailing backslash unless drive root like "C:\" */
    while (len > 3 && (out[len - 1] == L'\\' || out[len - 1] == L'/')) {
        out[--len] = L'\0';
    }
    return 1;
}

int g3_config_resolve_disc_data(G3Config *cfg, const wchar_t *override_path) {
    if (override_path && override_path[0]) {
        return resolve_relative_to_exe(cfg->disc_data, MAX_PATH, cfg->exe_dir, override_path);
    }

    wchar_t raw[MAX_PATH];
    raw[0] = L'\0';
    GetPrivateProfileStringW(L"Game", L"DiscData", L"", raw, MAX_PATH, cfg->ini_path);
    if (raw[0]) {
        return resolve_relative_to_exe(cfg->disc_data, MAX_PATH, cfg->exe_dir, raw);
    }

    /* Auto-detect: <exe_dir>\G3Part1LocalCD, then <exe_dir> */
    wchar_t candidate[MAX_PATH];
    if (g3_path_join(candidate, MAX_PATH, cfg->exe_dir, L"G3Part1LocalCD") &&
        has_g3cd0_marker(candidate)) {
        wcsncpy(cfg->disc_data, candidate, MAX_PATH - 1);
        cfg->disc_data[MAX_PATH - 1] = L'\0';
        return 1;
    }
    if (has_g3cd0_marker(cfg->exe_dir)) {
        wcsncpy(cfg->disc_data, cfg->exe_dir, MAX_PATH - 1);
        cfg->disc_data[MAX_PATH - 1] = L'\0';
        return 1;
    }

    /* Default fallback path for clear error reporting */
    g3_path_join(cfg->disc_data, MAX_PATH, cfg->exe_dir, L"G3Part1LocalCD");
    return 0;
}

int g3_config_load(G3Config *cfg, const wchar_t *exe_dir) {
    memset(cfg, 0, sizeof(*cfg));
    wcsncpy(cfg->exe_dir, exe_dir, MAX_PATH - 1);
    cfg->exe_dir[MAX_PATH - 1] = L'\0';

    g3_path_join(cfg->ini_path, MAX_PATH, cfg->exe_dir, L"genesis3.ini");
    g3_path_join(cfg->log_path, MAX_PATH, cfg->exe_dir, L"G3Portable.log");

    cfg->windowed = (int)GetPrivateProfileIntW(L"Game", L"Windowed", 1, cfg->ini_path);
    cfg->locale_shim = (int)GetPrivateProfileIntW(L"Game", L"LocaleShim", 1, cfg->ini_path);
    cfg->cdda_shim = (int)GetPrivateProfileIntW(L"Game", L"BuiltinCDDA", 1, cfg->ini_path);
    cfg->music_volume = (int)GetPrivateProfileIntW(L"Game", L"MusicVolume", 100, cfg->ini_path);
    if (cfg->music_volume < 0) cfg->music_volume = 0;
    if (cfg->music_volume > 100) cfg->music_volume = 100;
    cfg->debug_log = (int)GetPrivateProfileIntW(L"Game", L"DebugLog", 0, cfg->ini_path);

    wchar_t music_raw[MAX_PATH];
    music_raw[0] = L'\0';
    GetPrivateProfileStringW(L"Game", L"MusicDir", L"Music", music_raw, MAX_PATH, cfg->ini_path);
    if (!resolve_relative_to_exe(cfg->music_dir, MAX_PATH, cfg->exe_dir, music_raw[0] ? music_raw : L"Music")) {
        g3_path_join(cfg->music_dir, MAX_PATH, cfg->exe_dir, L"Music");
    }

    wchar_t compat_str[32];
    GetPrivateProfileStringW(L"Game", L"CompatLayer", L"auto", compat_str, 32, cfg->ini_path);
    if (_wcsicmp(compat_str, L"force") == 0 || _wcsicmp(compat_str, L"1") == 0 ||
        _wcsicmp(compat_str, L"on") == 0) {
        cfg->compat_layer = G3_COMPAT_FORCE;
    } else if (_wcsicmp(compat_str, L"off") == 0 || _wcsicmp(compat_str, L"0") == 0) {
        cfg->compat_layer = G3_COMPAT_OFF;
    } else {
        cfg->compat_layer = G3_COMPAT_AUTO;
    }

    wchar_t extra_w[256];
    extra_w[0] = L'\0';
    GetPrivateProfileStringW(L"Game", L"ExtraArgs", L"", extra_w, 256, cfg->ini_path);
    if (extra_w[0]) {
        WideCharToMultiByte(CP_ACP, 0, extra_w, -1, cfg->extra_args, (int)sizeof(cfg->extra_args), NULL, NULL);
    }

    g3_config_resolve_disc_data(cfg, NULL);
    return 1;
}

static int hex_nibble(wchar_t ch) {
    if (ch >= L'0' && ch <= L'9') return (int)(ch - L'0');
    if (ch >= L'a' && ch <= L'f') return (int)(ch - L'a' + 10);
    if (ch >= L'A' && ch <= L'F') return (int)(ch - L'A' + 10);
    return -1;
}

static int ascii_to_wide(const char *src, wchar_t *dst, int cap) {
    if (!src || !dst || cap <= 0) {
        return 0;
    }
    int n = MultiByteToWideChar(CP_ACP, 0, src, -1, dst, cap);
    if (n <= 0) {
        dst[0] = L'\0';
        return 0;
    }
    return 1;
}

int g3_ini_read_binary(
    const wchar_t *ini_path,
    const wchar_t *section,
    const char *value_name,
    unsigned char *buf,
    DWORD *buf_len
) {
    if (!ini_path || !section || !value_name || !value_name[0]) {
        return 0;
    }
    wchar_t key_w[128];
    if (!ascii_to_wide(value_name, key_w, 128)) {
        return 0;
    }

    wchar_t sentinel[] = L"\x01__G3_MISSING__";
    wchar_t val[2048];
    GetPrivateProfileStringW(section, key_w, sentinel, val, 2048, ini_path);
    if (wcscmp(val, sentinel) == 0) {
        return 0;
    }

    unsigned char decoded[1024];
    DWORD decoded_len = 0;

    if (_wcsnicmp(val, L"hex:", 4) == 0) {
        const wchar_t *p = val + 4;
        while (*p && decoded_len < sizeof(decoded)) {
            if (*p == L' ' || *p == L'\t' || *p == L',') {
                p++;
                continue;
            }
            int hi = hex_nibble(p[0]);
            int lo = p[1] ? hex_nibble(p[1]) : -1;
            if (hi < 0 || lo < 0) {
                return 0;
            }
            decoded[decoded_len++] = (unsigned char)((hi << 4) | lo);
            p += 2;
        }
    } else {
        /* Allow manual decimal DWORD values in INI (e.g. "1" or "0"). */
        wchar_t *end = NULL;
        unsigned long num = wcstoul(val, &end, 10);
        if (end == val || *end != L'\0') {
            return 0;
        }
        decoded[0] = (unsigned char)(num & 0xFFu);
        decoded[1] = (unsigned char)((num >> 8) & 0xFFu);
        decoded[2] = (unsigned char)((num >> 16) & 0xFFu);
        decoded[3] = (unsigned char)((num >> 24) & 0xFFu);
        decoded_len = 4;
    }

    if (!buf_len) {
        return 1;
    }
    if (!buf) {
        *buf_len = decoded_len;
        return 1;
    }
    if (*buf_len < decoded_len) {
        *buf_len = decoded_len;
        return -1;
    }
    if (decoded_len > 0) {
        memcpy(buf, decoded, decoded_len);
    }
    *buf_len = decoded_len;
    return 1;
}

int g3_ini_write_binary(
    const wchar_t *ini_path,
    const wchar_t *section,
    const char *value_name,
    const unsigned char *data,
    DWORD data_len
) {
    static const wchar_t kHex[] = L"0123456789abcdef";
    if (!ini_path || !section || !value_name || !value_name[0]) {
        return 0;
    }
    if (data_len > 1020) {
        return 0;
    }
    wchar_t key_w[128];
    if (!ascii_to_wide(value_name, key_w, 128)) {
        return 0;
    }
    wchar_t val[2060];
    wcscpy(val, L"hex:");
    size_t pos = 4;
    for (DWORD i = 0; i < data_len; i++) {
        val[pos++] = kHex[(data[i] >> 4) & 0x0Fu];
        val[pos++] = kHex[data[i] & 0x0Fu];
    }
    val[pos] = L'\0';
    return WritePrivateProfileStringW(section, key_w, val, ini_path) ? 1 : 0;
}

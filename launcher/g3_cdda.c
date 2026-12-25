#include "g3_cdda.h"
#include "g3_config.h"

#include <mmsystem.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#define G3_CDDA_NUM_BUFS 4
#define G3_CDDA_BUF_SIZE 32768u

enum {
    CDDA_CLOSED  = 0,
    CDDA_STOPPED = 1,
    CDDA_PLAYING = 2,
    CDDA_PAUSED  = 3
};

typedef MMRESULT (WINAPI *waveOutOpenFn)(LPHWAVEOUT, UINT, LPCWAVEFORMATEX, DWORD_PTR, DWORD_PTR, DWORD);
typedef MMRESULT (WINAPI *waveOutPrepareHeaderFn)(HWAVEOUT, LPWAVEHDR, UINT);
typedef MMRESULT (WINAPI *waveOutWriteFn)(HWAVEOUT, LPWAVEHDR, UINT);
typedef MMRESULT (WINAPI *waveOutUnprepareHeaderFn)(HWAVEOUT, LPWAVEHDR, UINT);
typedef MMRESULT (WINAPI *waveOutPauseFn)(HWAVEOUT);
typedef MMRESULT (WINAPI *waveOutRestartFn)(HWAVEOUT);
typedef MMRESULT (WINAPI *waveOutResetFn)(HWAVEOUT);
typedef MMRESULT (WINAPI *waveOutCloseFn)(HWAVEOUT);
typedef MMRESULT (WINAPI *waveOutSetVolumeFn)(HWAVEOUT, DWORD);

static HMODULE                  g_sys_winmm = NULL;
static waveOutOpenFn            p_waveOutOpen = NULL;
static waveOutPrepareHeaderFn   p_waveOutPrepareHeader = NULL;
static waveOutWriteFn           p_waveOutWrite = NULL;
static waveOutUnprepareHeaderFn p_waveOutUnprepareHeader = NULL;
static waveOutPauseFn           p_waveOutPause = NULL;
static waveOutRestartFn         p_waveOutRestart = NULL;
static waveOutResetFn           p_waveOutReset = NULL;
static waveOutCloseFn           p_waveOutClose = NULL;
static waveOutSetVolumeFn       p_waveOutSetVolume = NULL;

static int              g_initialized = 0;
static CRITICAL_SECTION g_cs;
static wchar_t          g_music_dir[MAX_PATH] = {0};
static int              g_state = CDDA_CLOSED;
static unsigned int     g_current_track = 0;
static HWND             g_notify_hwnd = NULL;
static int              g_volume_percent = 100;
static int              g_bgm_gain = 127;
static int              g_volume_dirty = 0;
static volatile LONG    g_generation = 0;
static HANDLE           g_wake_event = NULL;
static HANDLE           g_wave_event = NULL;
static HANDLE           g_worker_thread = NULL;
static int              g_quit_worker = 0;

static int load_system_winmm(void) {
    if (g_sys_winmm) {
        return 1;
    }
    wchar_t sys_dir[MAX_PATH];
    UINT n = GetSystemDirectoryW(sys_dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        g3_log("CDDA: GetSystemDirectoryW failed");
        return 0;
    }
    wchar_t dll_path[MAX_PATH];
    if (!g3_path_join(dll_path, MAX_PATH, sys_dir, L"winmm.dll")) {
        return 0;
    }
    HMODULE mod = LoadLibraryW(dll_path);
    if (!mod) {
        g3_log("CDDA: LoadLibraryW(system winmm.dll) failed err=%lu", (unsigned long)GetLastError());
        return 0;
    }

    p_waveOutOpen            = (waveOutOpenFn)(void *)GetProcAddress(mod, "waveOutOpen");
    p_waveOutPrepareHeader   = (waveOutPrepareHeaderFn)(void *)GetProcAddress(mod, "waveOutPrepareHeader");
    p_waveOutWrite           = (waveOutWriteFn)(void *)GetProcAddress(mod, "waveOutWrite");
    p_waveOutUnprepareHeader = (waveOutUnprepareHeaderFn)(void *)GetProcAddress(mod, "waveOutUnprepareHeader");
    p_waveOutPause           = (waveOutPauseFn)(void *)GetProcAddress(mod, "waveOutPause");
    p_waveOutRestart         = (waveOutRestartFn)(void *)GetProcAddress(mod, "waveOutRestart");
    p_waveOutReset           = (waveOutResetFn)(void *)GetProcAddress(mod, "waveOutReset");
    p_waveOutClose           = (waveOutCloseFn)(void *)GetProcAddress(mod, "waveOutClose");
    p_waveOutSetVolume       = (waveOutSetVolumeFn)(void *)GetProcAddress(mod, "waveOutSetVolume");

    if (!p_waveOutOpen || !p_waveOutPrepareHeader || !p_waveOutWrite ||
        !p_waveOutUnprepareHeader || !p_waveOutPause || !p_waveOutRestart ||
        !p_waveOutReset || !p_waveOutClose || !p_waveOutSetVolume) {
        g3_log("CDDA: missing waveOut exports in system winmm.dll");
        FreeLibrary(mod);
        return 0;
    }
    g_sys_winmm = mod;
    return 1;
}

static DWORD read_le32(const unsigned char *p) {
    return (DWORD)p[0] | ((DWORD)p[1] << 8) | ((DWORD)p[2] << 16) | ((DWORD)p[3] << 24);
}

static WORD read_le16(const unsigned char *p) {
    return (WORD)((WORD)p[0] | ((WORD)p[1] << 8));
}

static int parse_wav_file(
    HANDLE hFile,
    WAVEFORMATEX *wfx_out,
    DWORD *data_offset_out,
    DWORD *data_size_out
) {
    unsigned char hdr[12];
    DWORD rd = 0;
    if (!ReadFile(hFile, hdr, 12, &rd, NULL) || rd != 12) {
        return 0;
    }
    if (memcmp(hdr, "RIFF", 4) != 0 || memcmp(hdr + 8, "WAVE", 4) != 0) {
        return 0;
    }

    int got_fmt = 0;
    int got_data = 0;
    DWORD offset = 12;
    LARGE_INTEGER file_size;
    if (!GetFileSizeEx(hFile, &file_size)) {
        return 0;
    }

    memset(wfx_out, 0, sizeof(*wfx_out));
    *data_offset_out = 0;
    *data_size_out = 0;

    while ((LONGLONG)offset + 8 <= file_size.QuadPart) {
        LARGE_INTEGER pos;
        pos.QuadPart = (LONGLONG)offset;
        if (!SetFilePointerEx(hFile, pos, NULL, FILE_BEGIN)) {
            return 0;
        }
        unsigned char ch[8];
        if (!ReadFile(hFile, ch, 8, &rd, NULL) || rd != 8) {
            return 0;
        }
        DWORD chunk_size = read_le32(ch + 4);
        DWORD body_off = offset + 8;

        if (memcmp(ch, "fmt ", 4) == 0) {
            if (chunk_size < 16) {
                return 0;
            }
            unsigned char fmt[16];
            if (!ReadFile(hFile, fmt, 16, &rd, NULL) || rd != 16) {
                return 0;
            }
            wfx_out->wFormatTag      = read_le16(fmt + 0);
            wfx_out->nChannels       = read_le16(fmt + 2);
            wfx_out->nSamplesPerSec  = read_le32(fmt + 4);
            wfx_out->nAvgBytesPerSec = read_le32(fmt + 8);
            wfx_out->nBlockAlign     = read_le16(fmt + 12);
            wfx_out->wBitsPerSample  = read_le16(fmt + 14);
            wfx_out->cbSize          = 0;

            if (wfx_out->wFormatTag != WAVE_FORMAT_PCM ||
                (wfx_out->nChannels != 1 && wfx_out->nChannels != 2) ||
                (wfx_out->wBitsPerSample != 8 && wfx_out->wBitsPerSample != 16) ||
                wfx_out->nSamplesPerSec == 0) {
                return 0;
            }
            got_fmt = 1;
        } else if (memcmp(ch, "data", 4) == 0) {
            *data_offset_out = body_off;
            *data_size_out = chunk_size;
            got_data = 1;
        }

        if (got_fmt && got_data) {
            return 1;
        }
        DWORD step = (chunk_size + 1u) & ~1u;
        if (step < chunk_size || body_off + step < body_off) {
            return 0;
        }
        offset = body_off + step;
    }
    return 0;
}

static DWORD compute_wave_volume(int vol_percent, int bgm_gain) {
    if (vol_percent < 0) vol_percent = 0;
    if (vol_percent > 100) vol_percent = 100;
    if (bgm_gain < 0) bgm_gain = 0;
    if (bgm_gain > 127) bgm_gain = 127;
    DWORD scaled = (DWORD)(((unsigned long long)0xFFFFu * (unsigned)vol_percent * (unsigned)bgm_gain) / (100u * 127u));
    if (scaled > 0xFFFFu) scaled = 0xFFFFu;
    return (scaled << 16) | scaled;
}

static void build_track_path(wchar_t *out, size_t cap, unsigned int track) {
    wchar_t leaf[32];
    _snwprintf(leaf, 32, L"Track%02u.wav", track);
    leaf[31] = L'\0';
    g3_path_join(out, cap, g_music_dir, leaf);
}

static unsigned int count_available_tracks(void) {
    unsigned int max_track = 0;
    for (unsigned int t = 2; t <= 99; t++) {
        wchar_t path[MAX_PATH];
        build_track_path(path, MAX_PATH, t);
        if (g3_file_exists(path)) {
            max_track = t;
        }
    }
    return (max_track >= 2) ? max_track : 1;
}

static DWORD WINAPI cdda_worker_proc(LPVOID param) {
    (void)param;

    BYTE *bufs[G3_CDDA_NUM_BUFS];
    WAVEHDR hdrs[G3_CDDA_NUM_BUFS];
    memset(bufs, 0, sizeof(bufs));
    memset(hdrs, 0, sizeof(hdrs));

    for (int i = 0; i < G3_CDDA_NUM_BUFS; i++) {
        bufs[i] = (BYTE *)HeapAlloc(GetProcessHeap(), 0, G3_CDDA_BUF_SIZE);
    }

    for (;;) {
        unsigned int track = 0;
        LONG gen = 0;
        HWND notify_hwnd = NULL;
        int vol_pct = 100;
        int bgm_gain = 127;

        EnterCriticalSection(&g_cs);
        while (g_state != CDDA_PLAYING && !g_quit_worker) {
            LeaveCriticalSection(&g_cs);
            WaitForSingleObject(g_wake_event, 200);
            EnterCriticalSection(&g_cs);
        }
        if (g_quit_worker) {
            LeaveCriticalSection(&g_cs);
            break;
        }
        track = g_current_track;
        gen = g_generation;
        notify_hwnd = g_notify_hwnd;
        vol_pct = g_volume_percent;
        bgm_gain = g_bgm_gain;
        g_volume_dirty = 0;
        LeaveCriticalSection(&g_cs);

        wchar_t wav_path[MAX_PATH];
        build_track_path(wav_path, MAX_PATH, track);
        HANDLE hFile = CreateFileW(
            wav_path,
            GENERIC_READ,
            FILE_SHARE_READ,
            NULL,
            OPEN_EXISTING,
            FILE_ATTRIBUTE_NORMAL | FILE_FLAG_SEQUENTIAL_SCAN,
            NULL
        );
        if (hFile == INVALID_HANDLE_VALUE) {
            g3_log("CDDA: track %02u not found", track);
            EnterCriticalSection(&g_cs);
            if (g_generation == gen && g_state == CDDA_PLAYING) {
                g_state = CDDA_STOPPED;
            }
            LeaveCriticalSection(&g_cs);
            continue;
        }

        WAVEFORMATEX wfx;
        DWORD data_off = 0;
        DWORD data_size = 0;
        if (!parse_wav_file(hFile, &wfx, &data_off, &data_size)) {
            g3_log("CDDA: track %02u invalid WAV header", track);
            CloseHandle(hFile);
            EnterCriticalSection(&g_cs);
            if (g_generation == gen && g_state == CDDA_PLAYING) {
                g_state = CDDA_STOPPED;
            }
            LeaveCriticalSection(&g_cs);
            continue;
        }

        LARGE_INTEGER start_pos;
        start_pos.QuadPart = (LONGLONG)data_off;
        SetFilePointerEx(hFile, start_pos, NULL, FILE_BEGIN);

        HWAVEOUT hwo = NULL;
        MMRESULT mr = p_waveOutOpen(&hwo, WAVE_MAPPER, &wfx, (DWORD_PTR)g_wave_event, 0, CALLBACK_EVENT);
        if (mr != MMSYSERR_NOERROR || !hwo) {
            g3_log("CDDA: waveOutOpen failed mmr=%u", (unsigned)mr);
            CloseHandle(hFile);
            EnterCriticalSection(&g_cs);
            if (g_generation == gen && g_state == CDDA_PLAYING) {
                g_state = CDDA_STOPPED;
            }
            LeaveCriticalSection(&g_cs);
            continue;
        }

        p_waveOutSetVolume(hwo, compute_wave_volume(vol_pct, bgm_gain));
        g3_log("CDDA: playing Track%02u.wav (%luHz %uch %ubps, %lu bytes)",
               track, (unsigned long)wfx.nSamplesPerSec, (unsigned)wfx.nChannels,
               (unsigned)wfx.wBitsPerSample, (unsigned long)data_size);

        DWORD bytes_remaining = data_size;
        int prepared[G3_CDDA_NUM_BUFS];
        int in_flight[G3_CDDA_NUM_BUFS];
        memset(prepared, 0, sizeof(prepared));
        memset(in_flight, 0, sizeof(in_flight));

        for (int i = 0; i < G3_CDDA_NUM_BUFS; i++) {
            if (!bufs[i]) {
                continue;
            }
            memset(&hdrs[i], 0, sizeof(hdrs[i]));
            hdrs[i].lpData = (LPSTR)bufs[i];
            hdrs[i].dwBufferLength = G3_CDDA_BUF_SIZE;
            if (p_waveOutPrepareHeader(hwo, &hdrs[i], sizeof(WAVEHDR)) == MMSYSERR_NOERROR) {
                prepared[i] = 1;
            }
        }

        /* Prime initial buffers */
        for (int i = 0; i < G3_CDDA_NUM_BUFS && bytes_remaining > 0; i++) {
            if (!prepared[i]) {
                continue;
            }
            DWORD want = (bytes_remaining < G3_CDDA_BUF_SIZE) ? bytes_remaining : G3_CDDA_BUF_SIZE;
            DWORD rd = 0;
            if (!ReadFile(hFile, bufs[i], want, &rd, NULL) || rd == 0) {
                bytes_remaining = 0;
                break;
            }
            bytes_remaining -= rd;
            hdrs[i].dwBufferLength = rd;
            hdrs[i].dwFlags &= ~WHDR_DONE;
            if (p_waveOutWrite(hwo, &hdrs[i], sizeof(WAVEHDR)) == MMSYSERR_NOERROR) {
                in_flight[i] = 1;
            }
        }

        int is_paused = 0;
        int reached_eof = 0;
        HANDLE waits[2] = { g_wake_event, g_wave_event };

        for (;;) {
            int cur_state = 0;
            int quit = 0;
            int dirty = 0;
            LONG cur_gen = 0;

            EnterCriticalSection(&g_cs);
            cur_state = g_state;
            quit = g_quit_worker;
            cur_gen = g_generation;
            if (g_volume_dirty) {
                dirty = 1;
                vol_pct = g_volume_percent;
                bgm_gain = g_bgm_gain;
                g_volume_dirty = 0;
            }
            LeaveCriticalSection(&g_cs);

            if (quit || cur_gen != gen || cur_state == CDDA_STOPPED || cur_state == CDDA_CLOSED) {
                break;
            }
            if (dirty) {
                p_waveOutSetVolume(hwo, compute_wave_volume(vol_pct, bgm_gain));
            }
            if (cur_state == CDDA_PAUSED && !is_paused) {
                p_waveOutPause(hwo);
                is_paused = 1;
            } else if (cur_state == CDDA_PLAYING && is_paused) {
                p_waveOutRestart(hwo);
                is_paused = 0;
            }

            int active = 0;
            for (int i = 0; i < G3_CDDA_NUM_BUFS; i++) {
                if (!prepared[i]) {
                    continue;
                }
                if (in_flight[i] && !(hdrs[i].dwFlags & WHDR_DONE)) {
                    active++;
                    continue;
                }
                in_flight[i] = 0;
                if (bytes_remaining > 0) {
                    DWORD want = (bytes_remaining < G3_CDDA_BUF_SIZE) ? bytes_remaining : G3_CDDA_BUF_SIZE;
                    DWORD rd = 0;
                    if (!ReadFile(hFile, bufs[i], want, &rd, NULL) || rd == 0) {
                        bytes_remaining = 0;
                        continue;
                    }
                    bytes_remaining -= rd;
                    hdrs[i].dwBufferLength = rd;
                    hdrs[i].dwFlags &= ~WHDR_DONE;
                    if (p_waveOutWrite(hwo, &hdrs[i], sizeof(WAVEHDR)) == MMSYSERR_NOERROR) {
                        in_flight[i] = 1;
                        active++;
                    }
                }
            }

            if (bytes_remaining == 0 && active == 0) {
                reached_eof = 1;
                break;
            }
            WaitForMultipleObjects(2, waits, FALSE, 100);
        }

        if (!reached_eof) {
            p_waveOutReset(hwo);
        }
        for (int i = 0; i < G3_CDDA_NUM_BUFS; i++) {
            if (prepared[i]) {
                p_waveOutUnprepareHeader(hwo, &hdrs[i], sizeof(WAVEHDR));
            }
        }
        p_waveOutClose(hwo);
        CloseHandle(hFile);

        if (reached_eof) {
            HWND notify = NULL;
            EnterCriticalSection(&g_cs);
            if (g_generation == gen && g_state == CDDA_PLAYING) {
                g_state = CDDA_STOPPED;
                notify = notify_hwnd;
            }
            LeaveCriticalSection(&g_cs);
            g3_log("CDDA: finished Track%02u.wav", track);
            if (notify && IsWindow(notify)) {
                PostMessageW(notify, MM_MCINOTIFY, MCI_NOTIFY_SUCCESSFUL, (LPARAM)G3_CDDA_DEVID);
            }
        }
    }

    for (int i = 0; i < G3_CDDA_NUM_BUFS; i++) {
        if (bufs[i]) {
            HeapFree(GetProcessHeap(), 0, bufs[i]);
        }
    }
    return 0;
}

int g3_cdda_init(const wchar_t *music_dir, int volume_percent) {
    if (g_initialized) {
        return 1;
    }
    if (!load_system_winmm()) {
        return 0;
    }

    InitializeCriticalSection(&g_cs);
    wcsncpy(g_music_dir, music_dir ? music_dir : L"", MAX_PATH - 1);
    g_music_dir[MAX_PATH - 1] = L'\0';
    if (volume_percent < 0) volume_percent = 0;
    if (volume_percent > 100) volume_percent = 100;
    g_volume_percent = volume_percent;
    g_bgm_gain = 127;
    g_volume_dirty = 0;
    g_state = CDDA_CLOSED;
    g_current_track = 0;
    g_notify_hwnd = NULL;
    g_generation = 0;
    g_quit_worker = 0;

    g_wake_event = CreateEventW(NULL, FALSE, FALSE, NULL);
    g_wave_event = CreateEventW(NULL, FALSE, FALSE, NULL);
    if (!g_wake_event || !g_wave_event) {
        if (g_wake_event) { CloseHandle(g_wake_event); g_wake_event = NULL; }
        if (g_wave_event) { CloseHandle(g_wave_event); g_wave_event = NULL; }
        DeleteCriticalSection(&g_cs);
        return 0;
    }

    g_worker_thread = CreateThread(NULL, 0, cdda_worker_proc, NULL, 0, NULL);
    if (!g_worker_thread) {
        CloseHandle(g_wake_event); g_wake_event = NULL;
        CloseHandle(g_wave_event); g_wave_event = NULL;
        DeleteCriticalSection(&g_cs);
        return 0;
    }

    g_initialized = 1;
    g3_log("CDDA: initialized (volume=%d%%)", g_volume_percent);
    return 1;
}

void g3_cdda_set_bgm_gain(int bgm_main_0_to_127) {
    if (!g_initialized) {
        return;
    }
    if (bgm_main_0_to_127 < 0) bgm_main_0_to_127 = 0;
    if (bgm_main_0_to_127 > 127) bgm_main_0_to_127 = 127;
    EnterCriticalSection(&g_cs);
    g_bgm_gain = bgm_main_0_to_127;
    g_volume_dirty = 1;
    LeaveCriticalSection(&g_cs);
    SetEvent(g_wake_event);
}

void g3_cdda_shutdown(void) {
    if (!g_initialized) {
        return;
    }
    EnterCriticalSection(&g_cs);
    g_quit_worker = 1;
    g_state = CDDA_CLOSED;
    InterlockedIncrement(&g_generation);
    LeaveCriticalSection(&g_cs);

    if (g_wake_event) {
        SetEvent(g_wake_event);
    }
    if (g_worker_thread) {
        WaitForSingleObject(g_worker_thread, 2000);
        CloseHandle(g_worker_thread);
        g_worker_thread = NULL;
    }
    if (g_wake_event) {
        CloseHandle(g_wake_event);
        g_wake_event = NULL;
    }
    if (g_wave_event) {
        CloseHandle(g_wave_event);
        g_wave_event = NULL;
    }
    DeleteCriticalSection(&g_cs);
    if (g_sys_winmm) {
        FreeLibrary(g_sys_winmm);
        g_sys_winmm = NULL;
    }
    g_initialized = 0;
    g3_log("CDDA: shut down");
}

static int is_cdaudio_open(DWORD_PTR flags, DWORD_PTR param) {
    const MCI_OPEN_PARMSA *p = (const MCI_OPEN_PARMSA *)param;
    if (!p || !(flags & MCI_OPEN_TYPE) || !p->lpstrDeviceType) {
        return 0;
    }
    if (flags & MCI_OPEN_TYPE_ID) {
        return (LOWORD((uintptr_t)p->lpstrDeviceType) == MCI_DEVTYPE_CD_AUDIO);
    }
    if (((uintptr_t)p->lpstrDeviceType >> 16) == 0) {
        return 0;
    }
    return (_stricmp(p->lpstrDeviceType, "cdaudio") == 0);
}

DWORD g3_cdda_mci_command(
    UINT dev_id,
    UINT msg,
    DWORD_PTR flags,
    DWORD_PTR param,
    int *handled_out
) {
    if (handled_out) {
        *handled_out = 0;
    }
    if (!g_initialized) {
        return 0;
    }

    if (msg == MCI_OPEN) {
        if (!is_cdaudio_open(flags, param)) {
            return 0;
        }
        MCI_OPEN_PARMSA *p = (MCI_OPEN_PARMSA *)param;
        p->wDeviceID = G3_CDDA_DEVID;
        EnterCriticalSection(&g_cs);
        InterlockedIncrement(&g_generation);
        g_state = CDDA_STOPPED;
        g_current_track = 0;
        LeaveCriticalSection(&g_cs);
        SetEvent(g_wake_event);
        g3_log("CDDA: MCI_OPEN(cdaudio) -> dev=0x%x", (unsigned)G3_CDDA_DEVID);
        if (handled_out) *handled_out = 1;
        return 0;
    }

    if (dev_id != G3_CDDA_DEVID) {
        return 0;
    }
    if (handled_out) {
        *handled_out = 1;
    }

    switch (msg) {
    case MCI_SET:
        return 0;

    case MCI_PLAY: {
        const MCI_PLAY_PARMS *p = (const MCI_PLAY_PARMS *)param;
        EnterCriticalSection(&g_cs);
        if ((flags & MCI_FROM) && p) {
            unsigned int track = (unsigned int)(p->dwFrom & 0xFFu);
            InterlockedIncrement(&g_generation);
            g_current_track = track;
            g_notify_hwnd = (flags & MCI_NOTIFY) ? (HWND)(uintptr_t)p->dwCallback : NULL;
            g_state = CDDA_PLAYING;
            LeaveCriticalSection(&g_cs);
            SetEvent(g_wake_event);
            g3_log("CDDA: MCI_PLAY track=%02u (flags=0x%lx)", track, (unsigned long)flags);
        } else if (g_state == CDDA_PAUSED) {
            g_state = CDDA_PLAYING;
            LeaveCriticalSection(&g_cs);
            SetEvent(g_wake_event);
            g3_log("CDDA: MCI_PLAY (resume)");
        } else {
            LeaveCriticalSection(&g_cs);
        }
        return 0;
    }

    case MCI_PAUSE:
        EnterCriticalSection(&g_cs);
        if (g_state == CDDA_PLAYING) {
            g_state = CDDA_PAUSED;
        }
        LeaveCriticalSection(&g_cs);
        SetEvent(g_wake_event);
        g3_log("CDDA: MCI_PAUSE");
        return 0;

    case MCI_RESUME:
        EnterCriticalSection(&g_cs);
        if (g_state == CDDA_PAUSED) {
            g_state = CDDA_PLAYING;
        }
        LeaveCriticalSection(&g_cs);
        SetEvent(g_wake_event);
        g3_log("CDDA: MCI_RESUME");
        return 0;

    case MCI_STOP:
        EnterCriticalSection(&g_cs);
        InterlockedIncrement(&g_generation);
        g_state = CDDA_STOPPED;
        LeaveCriticalSection(&g_cs);
        SetEvent(g_wake_event);
        g3_log("CDDA: MCI_STOP");
        return 0;

    case MCI_CLOSE:
        EnterCriticalSection(&g_cs);
        InterlockedIncrement(&g_generation);
        g_state = CDDA_CLOSED;
        g_current_track = 0;
        LeaveCriticalSection(&g_cs);
        SetEvent(g_wake_event);
        g3_log("CDDA: MCI_CLOSE");
        return 0;

    case MCI_STATUS: {
        MCI_STATUS_PARMS *p = (MCI_STATUS_PARMS *)param;
        if (!p || !(flags & MCI_STATUS_ITEM)) {
            return 0;
        }
        EnterCriticalSection(&g_cs);
        int st = g_state;
        unsigned int cur = g_current_track;
        LeaveCriticalSection(&g_cs);

        switch (p->dwItem) {
        case MCI_STATUS_MODE:
            if (st == CDDA_PLAYING) {
                p->dwReturn = MCI_MODE_PLAY;
            } else if (st == CDDA_PAUSED) {
                p->dwReturn = MCI_MODE_PAUSE;
            } else {
                p->dwReturn = MCI_MODE_STOP;
            }
            break;
        case MCI_STATUS_NUMBER_OF_TRACKS:
            p->dwReturn = count_available_tracks();
            break;
        case MCI_STATUS_MEDIA_PRESENT:
        case MCI_STATUS_READY:
            p->dwReturn = TRUE;
            break;
        case MCI_STATUS_TIME_FORMAT:
            p->dwReturn = MCI_FORMAT_TMSF;
            break;
        case MCI_STATUS_CURRENT_TRACK:
            p->dwReturn = cur ? cur : 1;
            break;
        default:
            p->dwReturn = 0;
            break;
        }
        return 0;
    }

    default:
        return 0;
    }
}

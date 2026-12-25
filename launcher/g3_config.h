#ifndef G3_CONFIG_H
#define G3_CONFIG_H

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

#define G3_COMPAT_OFF   0
#define G3_COMPAT_FORCE 1
#define G3_COMPAT_AUTO  2

typedef struct G3Config {
    wchar_t exe_dir[MAX_PATH];
    wchar_t ini_path[MAX_PATH];
    wchar_t disc_data[MAX_PATH];
    wchar_t log_path[MAX_PATH];
    int windowed;
    int locale_shim;
    int cdda_shim;
    int music_volume;
    wchar_t music_dir[MAX_PATH];
    int compat_layer;
    int debug_log;
    char extra_args[256];
} G3Config;

void g3_log_init(const wchar_t *log_path, int enabled);
void g3_log(const char *fmt, ...);
void g3_log_close(void);

int g3_path_join(wchar_t *out, size_t cap, const wchar_t *dir, const wchar_t *leaf);
int g3_file_exists(const wchar_t *path);
int g3_dir_exists(const wchar_t *path);

int g3_config_load(G3Config *cfg, const wchar_t *exe_dir);
int g3_config_resolve_disc_data(G3Config *cfg, const wchar_t *override_path);

/* Returns: 1 = found & copied (or queried size if buf==NULL),
 *          0 = value not found (ERROR_FILE_NOT_FOUND),
 *         -1 = buffer too small (ERROR_MORE_DATA, *buf_len updated). */
int g3_ini_read_binary(
    const wchar_t *ini_path,
    const wchar_t *section,
    const char *value_name,
    unsigned char *buf,
    DWORD *buf_len
);

int g3_ini_write_binary(
    const wchar_t *ini_path,
    const wchar_t *section,
    const char *value_name,
    const unsigned char *data,
    DWORD data_len
);

#endif /* G3_CONFIG_H */

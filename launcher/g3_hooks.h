#ifndef G3_HOOKS_H
#define G3_HOOKS_H

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

#include "g3_config.h"

typedef struct G3HookContext {
    const G3Config *cfg;
    char cd_drive_letter;
    char cd_root_str[4];
    void (*on_exit_cleanup)(void);
    int patched_count;
    int missed_count;
} G3HookContext;

int g3_patch_iat(
    HMODULE module,
    const char *dll_name,
    const char *func_name,
    void *hook_fn,
    void **orig_out
);

void *g3_get_iat_entry(
    HMODULE module,
    const char *dll_name,
    const char *func_name
);

int g3_install_hooks(HMODULE hAlpha, G3HookContext *ctx);

#endif /* G3_HOOKS_H */

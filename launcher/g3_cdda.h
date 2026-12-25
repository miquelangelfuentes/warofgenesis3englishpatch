#ifndef G3_CDDA_H
#define G3_CDDA_H

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

#define G3_CDDA_DEVID 0x4733u

int   g3_cdda_init(const wchar_t *music_dir, int volume_percent);
void  g3_cdda_set_bgm_gain(int bgm_main_0_to_127);
void  g3_cdda_shutdown(void);

DWORD g3_cdda_mci_command(
    UINT dev_id,
    UINT msg,
    DWORD_PTR flags,
    DWORD_PTR param,
    int *handled_out
);

#endif /* G3_CDDA_H */

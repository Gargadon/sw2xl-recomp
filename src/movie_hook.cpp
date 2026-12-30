// Movies played by the base game.
#include <rex/ppc/recompiled_code.h>

REX_EXTERN(sub_823D7A40);
#define SW2_READ_MOVIE sub_823D7A40

#include "movie_hook.h"

REX_EXTERN(__imp__sub_823B1B68);
REX_EXTERN(__imp__sub_823B1E28);
REX_EXTERN(__imp__sub_823B1E80);
REX_EXTERN(__imp__sub_823B1F30);
REX_EXTERN(__imp__sub_823B1F90);

REX_HOOK_RAW(sub_823B1B68) { sw2_movie::Read(ctx, base, __imp__sub_823B1B68); }
REX_HOOK_RAW(sub_823B1E28) { sw2_movie::Flush(ctx, base, __imp__sub_823B1E28); }
REX_HOOK_RAW(sub_823B1E80) { sw2_movie::Destroy(ctx, base, __imp__sub_823B1E80); }
REX_HOOK_RAW(sub_823B1F30) { sw2_movie::Decode(ctx, base, __imp__sub_823B1F30); }
REX_HOOK_RAW(sub_823B1F90) { sw2_movie::GetPicture(ctx, base, __imp__sub_823B1F90); }

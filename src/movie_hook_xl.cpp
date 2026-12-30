// Movies played by the XL module.
#include <rex/ppc/recompiled_code.h>

REX_EXTERN(sub_883B7DE8);
#define SW2_READ_MOVIE sub_883B7DE8

#include "movie_hook.h"

REX_EXTERN(__imp__sub_88391F10);
REX_EXTERN(__imp__sub_883921D0);
REX_EXTERN(__imp__sub_88392228);
REX_EXTERN(__imp__sub_883922D8);
REX_EXTERN(__imp__sub_88392338);

REX_HOOK_RAW(sub_88391F10) { sw2_movie::Read(ctx, base, __imp__sub_88391F10); }
REX_HOOK_RAW(sub_883921D0) { sw2_movie::Flush(ctx, base, __imp__sub_883921D0); }
REX_HOOK_RAW(sub_88392228) { sw2_movie::Destroy(ctx, base, __imp__sub_88392228); }
REX_HOOK_RAW(sub_883922D8) { sw2_movie::Decode(ctx, base, __imp__sub_883922D8); }
REX_HOOK_RAW(sub_88392338) { sw2_movie::GetPicture(ctx, base, __imp__sub_88392338); }

#include "gpu_wait.h"

REX_EXTERN(__imp__sub_8830A178);

// The copy of the same function in the XL module.
REX_HOOK_RAW(sub_8830A178) {
  sw2::PaceGpuPoll();
  __imp__sub_8830A178(ctx, base);
}

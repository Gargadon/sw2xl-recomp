#include "gpu_wait.h"

REX_EXTERN(__imp__sub_82329750);

// Polls the GPU once for a wait of the base game.
REX_HOOK_RAW(sub_82329750) {
  sw2::PaceGpuPoll();
  __imp__sub_82329750(ctx, base);
}

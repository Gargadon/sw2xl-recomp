#include <rex/kernel/object/event_object.h>
#include <rex/kernel/object/object_table.h>
#include <rex/kernel/title_runtime.h>
#include <rex/logging/log_category.h>
#include <rex/ppc/context.h>

// Called after sub_82349710 clears the guest dispatch header's SignalState.
// The host event is separate from that header, so it needs the same reset.
void sw2_clear_host_event(PPCRegister& address) {
  auto* runtime = REX_RUNTIME();
  if (!runtime) return;
  auto event = runtime->GetObjectTable().Resolve<rex::kernel::EventObject>(address.u32);
  if (!event) {
    REXLOG_ERROR("Inline event reset: no host event for {:08X}", address.u32);
    return;
  }
  event->Reset();
  REXLOG_CAT_FIRST(rex::log::core, rex::log::Level::kInfo, 8,
                   "Inline event reset synchronized: guest={:08X}", address.u32);
}

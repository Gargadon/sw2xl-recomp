// The graphics library of the game polls the GPU progress in a loop. Between
// polls it runs db16cyc, which yields the core on the console and does nothing
// in recompiled code, so the wait kept a whole host core busy.
#pragma once

#include <rex/ppc/hook.h>

#include <chrono>
#include <cstdlib>

#ifdef _WIN32
#include <Windows.h>
#else
#include <time.h>
#endif

namespace sw2 {

// SW2_GPU_SPIN=1 restores the busy wait, to compare both.
inline bool GpuSpinRequested() {
  static const bool requested = [] {
    const char* value = std::getenv("SW2_GPU_SPIN");
    return value && value[0] == '1' && value[1] == '\0';
  }();
  return requested;
}

// rex::thread::SleepFor spins for its last 250 us, longer than this whole sleep.
inline void ShortSleep() {
#ifdef _WIN32
  struct Timer {
    HANDLE handle = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,
                                           TIMER_ALL_ACCESS);
    ~Timer() {
      if (handle) CloseHandle(handle);
    }
  };
  thread_local Timer timer;
  LARGE_INTEGER due{};
  due.QuadPart = -1000;  // 100 us, relative, in units of 100 ns.
  if (timer.handle && SetWaitableTimer(timer.handle, &due, 0, nullptr, nullptr, FALSE)) {
    WaitForSingleObject(timer.handle, 2);
  } else {
    SwitchToThread();
  }
#else
  const timespec duration{0, 100'000};
  nanosleep(&duration, nullptr);
#endif
}

// Runs before each poll. Short waits keep polling, so they end without delay.
inline void PaceGpuPoll() {
  if (GpuSpinRequested()) return;
  using Clock = std::chrono::steady_clock;
  constexpr auto kSpinTime = std::chrono::microseconds(50);
  constexpr auto kSameWait = std::chrono::microseconds(20);
  thread_local Clock::time_point start{}, last{};
  const auto now = Clock::now();
  if (now - last > kSameWait) start = now;  // The previous poll was of another wait.
  if (now - start >= kSpinTime) ShortSleep();
  last = Clock::now();
}

}  // namespace sw2

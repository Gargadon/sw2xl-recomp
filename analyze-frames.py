"""Summarizes a frame capture of run-perf.ps1 and what its slow frames share.

Usage: python analyze-frames.py out/perf/frames-<label>-<date>.csv [seconds per row]
"""
import csv
import sys

COLUMNS = ("gpu_busy_us", "gpu_wait_us", "cp_idle_us", "draw_calls", "vertices_processed",
           "pipeline_cache_misses", "pipelines_created_on_gpu_thread", "textures_loaded",
           "texture_load_bytes", "shared_memory_upload_bytes", "shared_memory_write_faults",
           "gpu_submissions", "command_buffer_stalls", "render_targets_created",
           "extent_estimator_vs_indices")


def value(row, key):
    return float(row.get(key) or 0)


def mean(rows, key):
    return sum(value(r, key) for r in rows) / len(rows)


def main():
    step = float(sys.argv[2]) if len(sys.argv) > 2 else 10
    with open(sys.argv[1], newline="") as file:
        rows = list(csv.DictReader(file))[1:]
    if not rows:
        sys.exit("The capture has no frames.")
    blocks, clock = {}, 0.0
    for row in rows:
        clock += value(row, "frame_time_us") / 1e6
        blocks.setdefault(int(clock // step), []).append(row)
    print(f"{len(rows)} frames, {clock:.0f} s")
    print("   sec   fps  p99ms  maxms  gpuMs waitMs idleMs draws   verts newPipe texLoad")
    for index, block in blocks.items():
        times = sorted(value(r, "frame_time_us") / 1000 for r in block)
        print(f"{index * step:6.0f} {1000 * len(times) / sum(times):5.1f} "
              f"{times[int(len(times) * .99)]:6.1f} {times[-1]:6.1f} "
              f"{mean(block, 'gpu_busy_us') / 1000:6.1f} {mean(block, 'gpu_wait_us') / 1000:6.1f} "
              f"{mean(block, 'cp_idle_us') / 1000:6.1f} {mean(block, 'draw_calls'):5.0f} "
              f"{mean(block, 'vertices_processed'):7.0f} "
              f"{sum(value(r, 'pipeline_cache_misses') for r in block):7.0f} "
              f"{mean(block, 'textures_loaded'):7.1f}")
    # Frames that draw a 3D scene. Menus and videos issue far fewer draws.
    scene = [r for r in rows if value(r, "draw_calls") >= 200]
    good = [r for r in scene if value(r, "frame_time_us") < 18000]
    slow = [r for r in scene if value(r, "frame_time_us") >= 20000]
    if not good or not slow:
        return
    print(f"\n3D scene: {len(good)} frames under 18 ms, {len(slow)} frames of 20 ms or more")
    print(f"{'average per frame':34}{'fast':>12}{'slow':>12}")
    for key in ("frame_time_us",) + COLUMNS:
        print(f"{key:34}{mean(good, key):12.1f}{mean(slow, key):12.1f}")


main()

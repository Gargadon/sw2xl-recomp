"""Compares captures of the unattended 3D demo, one line per file.

Usage: python compare-frames.py capture.csv [more.csv]
Record them with run-perf.ps1, no input and --gpu.vsync=false. With VSync the
GPU lowers its clock and hides the cost. The demo varies a little between runs:
record the baseline twice, and ignore differences smaller than theirs.
"""
import csv
import sys

SKIP, LENGTH = 2, 34  # Seconds after the first 3D frame, and seconds compared.


def value(row, key):
    return float(row.get(key) or 0)


print(f"{'capture':40}{'frames':>7}{'fps':>7}{'p99 ms':>8}{'gpu med':>9}{'gpu p95':>9}{'>16.7ms':>9}")
for path in sys.argv[1:]:
    with open(path, newline="") as file:
        rows = list(csv.DictReader(file))
    start = next((i for i, r in enumerate(rows) if value(r, "draw_calls") >= 200), None)
    clock, demo = 0.0, []
    for row in rows[start:] if start is not None else []:
        clock += value(row, "frame_time_us") / 1e6
        if SKIP < clock <= SKIP + LENGTH:
            demo.append(row)
    name = path.replace("\\", "/").rsplit("/", 1)[-1][:39]
    if not demo or clock < SKIP + LENGTH / 2:
        print(f"{name:40} too little of the 3D demo ({clock:.0f} s)")
        continue
    times = sorted(value(r, "frame_time_us") / 1000 for r in demo)
    busy = sorted(value(r, "gpu_busy_us") / 1000 for r in demo)
    print(f"{name:40}{len(demo):7}{1000 * len(times) / sum(times):7.1f}{times[int(len(times) * .99)]:8.1f}"
          f"{busy[len(busy) // 2]:9.1f}{busy[int(len(busy) * .95)]:9.1f}"
          f"{100 * sum(b > 16.7 for b in busy) / len(busy):8.1f}%")

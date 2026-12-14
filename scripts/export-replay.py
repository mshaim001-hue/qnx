"""Validate an actual QNX serial run, then generate the self-contained demo."""
import json
import re
import sys
from pathlib import Path

KEYS = {(mode, run) for mode in ("shared", "isolated") for run in range(1, 11)} | {("kill", 1)}


def parse(log):
    lines = log.splitlines()
    start = [i for i, s in enumerate(lines) if s.strip() == "PB_BOOT_BEGIN"]
    end = [i for i, s in enumerate(lines) if s.strip() == "PB_BOOT_END"]
    if len(start) != 1 or len(end) != 1 or end[0] <= start[0]:
        raise ValueError("Require one completed QNX boot evidence block")
    data = [s.strip() for s in lines[start[0] + 1:end[0]]]
    if not any(re.fullmatch(r"QNX 8[.][0-9.]+ x86pc", s) for s in data):
        raise ValueError("Missing QNX 8 guest identification")
    runs = {}
    summaries = {}
    display = None
    for line in data:
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "PB_TICK" and len(fields) == 7:
            mode = fields[1]
            run, i, due, actual, ok = map(int, fields[2:])
            key = (mode, run)
            if key not in KEYS or due != i * 20000 or actual < due or ok not in (0, 1):
                raise ValueError(f"Invalid tick in {key}")
            ticks = runs.setdefault(key, [])
            if i != len(ticks) or (ticks and actual < ticks[-1][1]):
                raise ValueError(f"Non-monotonic or missing tick in {key}")
            # C applies the limit in ns; serial output rounds down to us.
            if (ok and actual - due > 8000) or (not ok and actual - due < 8000):
                raise ValueError(f"Inconsistent timing flag in {key}")
            ticks.append([due, actual, ok])
        elif fields[0] == "PB_DISPLAY" and len(fields) == 4:
            run, killed, ready = map(int, fields[1:])
            if display is not None or run != 1 or not 201000 <= killed < ready < 980000 or ready-killed < 239999:
                raise ValueError("Invalid display recovery")
            display = [killed, ready]
        elif fields[0] == "PB_RESULT" and len(fields) == 6:
            mode = fields[1]
            run, count, late, gap = map(int, fields[2:])
            key = (mode, run)
            if key not in KEYS or key in summaries or len(runs.get(key, [])) != 50:
                raise ValueError(f"Unexpected summary in {key}")
            summaries[key] = [count, late, gap]
        elif line.startswith("PB_"):
            raise ValueError(f"Malformed evidence: {line}")
    if runs.keys() != KEYS or summaries.keys() != KEYS or display is None:
        raise ValueError("Incomplete matched dataset")
    evidence = []
    for mode, run in sorted(KEYS):
        key = (mode, run)
        ticks = runs[key]
        count, late, gap = summaries[key]
        observed_gap = max(b[1] - a[1] for a, b in zip(ticks, ticks[1:]))
        if count != 50 or len(ticks) != count or late != sum(not t[2] for t in ticks) or abs(gap - observed_gap) > 1:
            raise ValueError(f"Summary does not match ticks in {key}")
        evidence.append(dict(mode=mode, run=run, count=count, late=late, gap=gap, ticks=ticks, display=display if mode == "kill" else None))
    return evidence


def main():
    serial, template, output = map(Path, sys.argv[1:])
    content = template.read_text()
    if content.count("__RECORDED_JSON__") != 1:
        raise ValueError("Template must contain exactly one evidence marker")
    if content.count("__CAPTURE_JS__") != 1:
        raise ValueError("Missing capture script marker")
    content = content.replace("__CAPTURE_JS__", template.with_name("capture.js").read_text())
    evidence = parse(serial.read_text(errors="replace"))
    output.write_text(content.replace("__RECORDED_JSON__", json.dumps(evidence, separators=(",", ":"))))
    for g in evidence:
        print(f"{g['mode']} #{g['run']}: {g['late']}/50 missed; maximum update gap {g['gap']/1000:.3f} ms")


if __name__ == "__main__":
    main()

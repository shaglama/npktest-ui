#!/usr/bin/env python3
"""The arithmetic of WCAG 2.2 next to floating point (AT-TUI-13, 14, 15): contrast, how large a target has to be or how far from others, and how
much a focus ring has to change. How these rules are used on windows is in tests/t_rules.npk."""

import math
from pathlib import Path
import struct
import subprocess
import sys

from suite import Program, count, ROOT
import numpy

numbers = Program(ROOT / "tests/numbers.npk")
PIXEL = 64          # places are in 64ths of a logical pixel


def light(colours):
    """Relative luminance, as WCAG 2.2 has it since May 2021: with 0.04045"""
    c = colours / 255
    return numpy.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) @ [0.2126, 0.7152, 0.0722]


def ratio(pairs):
    a, b = light(pairs[:, :3].astype(float)), light(pairs[:, 3:].astype(float))
    return (numpy.maximum(a, b) + 0.05) / (numpy.minimum(a, b) + 0.05)


def check_contrast() -> None:
    grey = numpy.arange(256)
    greys = numpy.stack(numpy.meshgrid(grey, grey), -1).reshape(-1, 2)[:, [0, 0, 0, 1, 1, 1]]
    pairs = numpy.vstack([greys, numpy.random.default_rng(1).integers(0, 256, (count(300_000), 6))]).astype(numpy.uint8)
    (*_, out), = numbers.batch([], [(2, pairs.tobytes())], both=True)
    found, wanted = numpy.frombuffer(out, "<i4"), ratio(pairs)
    off = numpy.abs(found / 1000 - wanted)
    assert off.max() < 0.005, f"{off.max()} at {pairs[off.argmax()]}"
    for least in 3, 4.5, 7:
        other = (found >= least * 1000) != (wanted >= least)
        assert (numpy.abs(wanted[other] - least) < 0.005).all(), pairs[other][:3]
        # Nothing is let through that only rounding has made enough
        assert not ((found >= least * 1000) & (wanted < least - 1e-4)).any()
    assert found.max() == 21000 and found.min() == 1000
    table = subprocess.run([sys.executable, ROOT / "tools/gen_srgb_q24_lut.py", "--check"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert table.returncode == 0, table.stdout
    print(f"contrast: {len(pairs)} pairs of colours, at most {off.max():.4f} off")


def check_covering() -> None:
    cases = numpy.random.default_rng(2).integers(0, 256, (count(100_000), 7)).astype(numpy.uint8)
    (*_, out), = numbers.batch([], [(13, cases.tobytes())], both=True)
    found = numpy.frombuffer(out, numpy.uint8).reshape(-1, 3)[:, ::-1]
    share = cases[:, 6:].astype(float) / 255
    assert numpy.abs(found - (cases[:, :3] * share + cases[:, 3:6] * (1 - share))).max() <= 0.51
    print(f"covering: {len(cases)} colours on others")


def far_enough(a, b) -> bool:
    """SC 2.5.8: a circle of 24 pixels around the middle of `a` meets neither `b` nor, if that is too small as well, the circle of `b`"""
    (ax, ay, aw, ah), (bx, by, bw, bh) = a, b
    x, y = ax + aw / 2, ay + ah / 2
    near = math.hypot(max(bx - x, 0, x - bx - bw), max(by - y, 0, y - by - bh))
    if near < 12 * PIXEL:
        return False
    return (bw >= 24 * PIXEL and bh >= 24 * PIXEL) or math.hypot(bx + bw / 2 - x, by + bh / 2 - y) >= 24 * PIXEL


def targets(pairs) -> list[int]:
    (*_, out), = numbers.batch([], [(3, b"".join(struct.pack("<8q", *a, *b) for a, b in pairs))], both=True)
    return list(out)


def check_targets() -> None:
    px = lambda *v: tuple(x * PIXEL for x in v)
    # Those of the gate: 4 pixels between two of 20 x 20 are enough, and none aren't; nor is 1 beside something large
    known = [((0, 0, 20, 20), (24, 0, 20, 20), 1), ((0, 0, 20, 20), (20, 0, 20, 20), 0), ((0, 0, 20, 20), (21, -10, 100, 40), 0), ((0, 0, 20, 20), (22, -10, 100, 40), 1),
             ((0, 0, 24, 24), (24, 0, 24, 24), 3), ((0, 0, 23, 24), (23, 0, 24, 24), 0), ((0, 0, 20, 20), (0, 24, 20, 20), 1), ((0, 0, 20, 20), (19, 19, 20, 20), 1), ((0, 0, 20, 20), (18, 18, 20, 20), 0)]
    for (a, b, wanted), found in zip(known, targets([(px(*a), px(*b)) for a, b, _ in known])):
        assert found & 1 == wanted & 1 and (found >> 1) == (a[2] >= 24 and a[3] >= 24), (a, b, found)
    random = numpy.random.default_rng(3)
    pairs = []
    for _ in range(count(100_000)):
        unit = int(random.choice([1, 32, 64]))
        size = lambda: [int(v) * unit for v in random.integers(0, 50 * PIXEL // unit, 2)]
        a = (0, 0, *size())
        pairs.append((a, (*[int(v) * unit for v in random.integers(-60 * PIXEL // unit, 60 * PIXEL // unit, 2)], *size())))
    found = [f & 1 for f in targets(pairs)]
    wanted = [far_enough(a, b) for a, b in pairs]
    wrong = [(p, f) for p, f, w in zip(pairs, found, wanted) if f != w]
    assert not wrong and 0 < sum(found) < len(found), wrong[:3]
    # Whoever is too near is so from both sides, when both are too small
    small = [(a, b) for a, b in pairs if min(*a[2:], *b[2:]) > 0 and max(a[2:]) < 24 * PIXEL and max(b[2:]) < 24 * PIXEL]
    one, two = targets(small), targets([(b, a) for a, b in small])
    circles = [math.hypot(b[0] + b[2] / 2 - a[2] / 2, b[1] + b[3] / 2 - a[3] / 2) >= 24 * PIXEL for a, b in small]
    assert all(not (o & 1 or t & 1) for o, t, c in zip(one, two, circles) if not c)
    # Places that are out of this world are only far
    edge = 1 << 62
    assert [f & 1 for f in targets([((0, 0, 64, 64), (edge, -edge, 64, 64)), ((-edge, edge, edge, edge), (0, 0, 64, 64))])][0] == 1
    print(f"targets: {len(known)} known pairs and {len(pairs)} random ones")


def check_rings() -> None:
    random = numpy.random.default_rng(4)
    cases = []
    for _ in range(count(100_000)):
        w, h = (int(v) for v in random.integers(1, 800, 2))
        r = int(random.integers(0, min(w, h) // 2 + 1))
        need = 4 * w + 4 * h - (16 - 4 * math.pi) * r
        cases.append((max(0, int(need) + int(random.integers(-20, 21))), w, h, r))
    (*_, out), = numbers.batch([], [(9, b"".join(struct.pack("<4q", *c) for c in cases))], both=True)
    for (n, w, h, r), found in zip(cases, out):
        need = 4 * w + 4 * h - (16 - 4 * math.pi) * r
        assert abs(n - need) < 0.5 or (found & 1 == (n >= need)), (n, w, h, r)
        # Two pixels just inside have 16 fewer
        assert abs(n - need + 16) < 0.5 or (found >> 1 == (n >= need - 16)), (n, w, h, r)
    print(f"rings: {len(cases)} of them")


def main() -> None:
    check_contrast()
    check_covering()
    check_targets()
    check_rings()
    print(f"OK {Path(__file__).name}")


if __name__ == "__main__":
    main()

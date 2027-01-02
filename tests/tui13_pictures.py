#!/usr/bin/env python3
"""The comparison of two pictures, next to floating point and next to pixelmatch 7.2.0 itself (AT-TUI-09, 10, 11, 12).

Distances of colours are within 1 of the formula. Which pixels are wrong, and which ones are only smoothed in another way, is what
pixelmatch says, but for those within 1 of its threshold. Crowds, tiles and brightness agree with a model in numpy. Tiles in which nothing
changed aren't looked at pixel by pixel, and how long a frame of 1080p takes is printed."""

import io
import itertools
from pathlib import Path
import struct
import subprocess
import sys

from suite import Program, count, spread, ROOT
from assets import asset
import numpy
from PIL import Image, ImageDraw, ImageFont

numbers = Program(ROOT / "tests/numbers.npk")
EXACT, TOLERANT, CROSS = range(3)
MORE = "tiles", "changed", "different", "smooth", "wrong", "most_delta", "worst_x", "worst_y", "ssim", "mean"


def distance(pairs):
    """Kotsarenko and Ramos, as pixelmatch writes it"""
    d = pairs[:, :3].astype(float) - pairs[:, 3:]
    y = d @ [0.29889531, 0.58662247, 0.11448223]
    i = d @ [0.59597799, -0.27417610, -0.32180189]
    q = d @ [0.21147017, -0.52261711, 0.31114694]
    return 0.5053 * y * y + 0.299 * i * i + 0.1957 * q * q


def check_distances() -> None:
    random = numpy.random.default_rng(1)
    corners = [a + b for a in itertools.product((0, 255), repeat=3) for b in itertools.product((0, 255), repeat=3)]
    near = random.integers(0, 256, (count(100_000), 3))
    near = numpy.hstack([near, numpy.clip(near + random.integers(-12, 13, near.shape), 0, 255)])
    pairs = numpy.vstack([corners, random.integers(0, 256, (count(300_000), 6)), near]).astype(numpy.uint8)
    (*_, out), = numbers.batch([], [(1, pairs.tobytes())], both=True)
    found = numpy.frombuffer(out, "<i4")
    off = numpy.abs(found - distance(pairs))
    assert off.max() <= 1, f"{off.max()} at {pairs[off.argmax()]}"
    cyan_red = corners.index((0, 255, 255, 255, 0, 0))
    assert found.max() == found[cyan_red] and found[cyan_red] in (35214, 35215), found[cyan_red]
    print(f"distances: {len(pairs)} pairs, at most {off.max():.2f} off the formula")


def compare(pairs, profile: int, times: int = 1, both: bool = False):
    """[(same, wrong, crowd, ns, marks, {more})] of pairs of arrays of RGB, or RGBA with alpha multiplied in"""
    def bytes_of(a):
        if a.shape[2] == 3:
            a = numpy.dstack([a, numpy.full(a.shape[:2], 255, numpy.uint8)])
        return a[:, :, [2, 1, 0, 3]].tobytes()
    cases = [(4, a.shape[1], a.shape[0], profile, times, bytes_of(a) + bytes_of(b)) for a, b in pairs]
    out = []
    for (a, _), (same, wrong, crowd, took, data) in zip(pairs, numbers.batch([], cases, both=both)):
        h, w = a.shape[:2]
        out.append((same, wrong, crowd, took, numpy.frombuffer(data[:w * h], numpy.uint8).reshape(h, w), dict(zip(MORE, struct.unpack("<10q", data[w * h:])))))
    return out


def text(draw, at, words, size, colour) -> None:
    draw.text(at, words, colour, ImageFont.truetype(str(ROOT.parent / "npkgui/assets/fonts" / FONT), size))


FONT = next(p.name for p in sorted((ROOT.parent / "npkgui/assets/fonts").rglob("*.ttf")))


def pictures(random):
    """Pairs of pictures that are almost the same, in the ways that pictures are"""
    w, h = int(random.integers(1, 90)), int(random.integers(1, 90))
    kind = random.integers(6)
    if kind == 0:           # noise of a few colours, where the test for edges has most to do
        colours = random.integers(0, 256, (int(random.integers(2, 5)), 3))
        a, b = (colours[random.integers(0, len(colours), (h, w))].astype(numpy.uint8) for _ in range(2))
        keep = random.random((h, w)) < random.random()
        b[keep] = a[keep]
        return a, b
    if kind == 1:           # greys, in which many neighbours are as dark as each other
        a = random.integers(0, 4, (h, w, 1)).repeat(3, 2).astype(numpy.uint8) * 20
        b = numpy.clip(a.astype(int) + random.integers(-40, 41, (h, w, 1)), 0, 255).astype(numpy.uint8)
        return a, b
    scale = 4
    def drawn(dx, dy, smooth):
        picture = Image.new("RGB", (w * scale, h * scale), back)
        draw = ImageDraw.Draw(picture)
        draw.ellipse([v * scale + d for v, d in zip(round_box, (dx, dy, dx, dy))], colour)
        draw.line([v * scale + d for v, d in zip(line, (dx, dy, dx, dy))], other, scale * 2)
        text(draw, (4 * scale + dx, 4 * scale + dy), "Gg&8", 16 * scale, other)
        return numpy.asarray(picture.resize((w, h), smooth))
    back, colour, other = (tuple(map(int, random.integers(0, 256, 3))) for _ in range(3))
    round_box = [float(v) for v in (*random.integers(-5, 30, 2), *random.integers(30, 90, 2))]
    line = [float(v) for v in random.integers(0, 90, 4)]
    a = drawn(0, 0, Image.Resampling.BOX)
    b = drawn(*((0, 0) if kind == 2 else map(int, random.integers(-2, 3, 2))), Image.Resampling.BOX if kind == 4 else Image.Resampling.BILINEAR)
    return a, b


def model(a, b, marks):
    """The crowd, the tile least alike, and the brightness that is farthest off"""
    wrong = numpy.pad((marks == 3).astype(int), ((7, 7), (7, 7)))
    sums = numpy.cumsum(numpy.cumsum(numpy.pad(wrong, ((1, 0), (1, 0))), 0), 1)
    crowd = (sums[8:, 8:] - sums[:-8, 8:] - sums[8:, :-8] + sums[:-8, :-8]).max()
    light = [(p.astype(numpy.int64) @ [19589, 38444, 7503] + 32768) >> 16 for p in (a, b)]
    ssim, mean = 1000, 0
    h, w = a.shape[:2]
    for y in range(0, h, 64):
        for x in range(0, w, 64):
            tile = numpy.s_[y:y + 64, x:x + 64]
            if (a[tile] == b[tile]).all():
                continue
            p, q = light[0][tile], light[1][tile]
            each = []
            for v in range(0, p.shape[0], 8):
                for u in range(0, p.shape[1], 8):
                    s, t = p[v:v + 8, u:u + 8].astype(float), q[v:v + 8, u:u + 8].astype(float)
                    c1, c2 = 6.5025, 58.5225
                    each.append((2 * s.mean() * t.mean() + c1) * (2 * ((s * t).mean() - s.mean() * t.mean()) + c2)
                                / ((s.mean() ** 2 + t.mean() ** 2 + c1) * (s.var() + t.var() + c2)))
            ssim = min(ssim, numpy.mean(each) * 1000)
            mean = max(mean, abs(int((q - p).sum())) * 64 / p.size)
    return crowd, ssim, mean


def some_pairs(seed: int):
    random = numpy.random.default_rng(seed)
    return [pictures(random) for _ in range(count(40))]


def check_marks() -> None:
    pairs = [pair for some in spread(some_pairs, list(range(24))) for pair in some]
    said = b"".join(struct.pack("<II", a.shape[1], a.shape[0]) + b"".join(numpy.dstack([p, numpy.full(p.shape[:2], 255, numpy.uint8)]).tobytes() for p in (a, b)) for a, b in pairs)
    index = asset("pixelmatch") / "package/index.js"
    marks = subprocess.run(["node", ROOT / "tests/pixelmatch_marks.mjs", index], input=said, stdout=subprocess.PIPE, check=True).stdout
    at = smooth = wrong = close = 0
    for (a, b), (same, n, crowd, _, found, more) in zip(pairs, compare(pairs, TOLERANT, both=True)):
        h, w = a.shape[:2]
        theirs = numpy.frombuffer(marks[at:at + w * h], numpy.uint8).reshape(h, w)
        at += w * h
        ours = numpy.where(found == 1, 0, found)
        edge = numpy.abs(distance(numpy.dstack([a, b]).reshape(-1, 6)) - 352.15).reshape(h, w) < 1.5
        assert ((ours == theirs) | edge).all(), f"{w} x {h}: {(ours != theirs).sum()} pixels"
        assert ((found == 0) == (a == b).all(2)).all()
        smooth, wrong, close = smooth + (ours == 2).sum(), wrong + (ours == 3).sum(), close + edge.sum()
        m_crowd, m_ssim, m_mean = model(a, b, found)
        assert crowd == m_crowd and n == more["wrong"] == (found == 3).sum() and more["smooth"] == (found == 2).sum() and more["different"] == (found > 0).sum()
        assert abs(more["ssim"] - m_ssim) <= 1.01 and abs(more["mean"] - m_mean) <= 1, (more, m_ssim, m_mean)
        if crowd:
            x, y = more["worst_x"], more["worst_y"]
            assert (found[y:y + 8, x:x + 8] == 3).sum() == crowd, (x, y)
        assert same == (crowd == 0 and more["ssim"] >= 998 and more["mean"] <= 128)
    assert at == len(marks) and smooth > 1000 and wrong > 1000
    print(f"marks: {len(pairs)} pairs as pixelmatch has them: {smooth} pixels of edges, {wrong} wrong, {close} too close to call")


def check_alpha() -> None:
    """What can be seen through lies on white, in both pictures"""
    random = numpy.random.default_rng(3)
    alpha = random.integers(0, 256, (40, 40, 1))
    clear = (random.integers(0, 256, (40, 40, 3)) * alpha + 127) // 255
    on_white = numpy.minimum(clear + 255 - alpha, 255).astype(numpy.uint8)
    (same, wrong, *_, more), = compare([(numpy.dstack([clear, alpha]).astype(numpy.uint8), numpy.dstack([on_white, numpy.full((40, 40), 255, numpy.uint8)]))], TOLERANT, both=True)
    assert same and not wrong and more["most_delta"] == 0


def check_time() -> None:
    """AT-TUI-09: 1080p with 5 % of its tiles changed"""
    random = numpy.random.default_rng(4)
    a = numpy.asarray(Image.fromarray(random.integers(0, 256, (135, 240, 3), numpy.uint8)).resize((1920, 1080), Image.Resampling.BICUBIC))
    b = a.copy()
    tiles = [(x, y) for y in range(0, 1080, 64) for x in range(0, 1920, 64)]
    chosen = [tiles[i] for i in random.choice(len(tiles), round(len(tiles) * 0.05), replace=False)]
    for x, y in chosen:
        b[y + 8:y + 40, x + 8:x + 40] ^= 16
    (_, _, _, took, marks, more), = compare([(a, b)], TOLERANT, 20)
    (_, _, _, cull, _, none), = compare([(a, a)], TOLERANT, 40)
    assert more["tiles"] == len(tiles) == 510 and more["changed"] == len(chosen) and none["changed"] == 0
    print(f"time: 1920 x 1080 with {len(chosen)} changed tiles of {len(tiles)}: {took / 1e6:.2f} ms, and {cull / 1e6:.2f} ms when nothing changed")
    # On a busy machine, too
    assert cull < took < 200_000_000


def check_heat() -> None:
    """AT-TUI-12: what was expected, what is there, and where they differ, of other sizes, too"""
    random = numpy.random.default_rng(5)
    cases, pairs = [], []
    for _ in range(count(40)):
        a, b = pictures(random)
        if random.random() < 0.3:
            b = b[:int(random.integers(1, b.shape[0] + 1)), :int(random.integers(1, b.shape[1] + 1))]
        sides = [numpy.dstack([p, numpy.full(p.shape[:2], 255, numpy.uint8)]) for p in (a, b)]
        pairs.append(sides)
        cases.append((8, a.shape[1], a.shape[0], b.shape[1], b.shape[0], TOLERANT, b"".join(p[:, :, [2, 1, 0, 3]].tobytes() for p in sides)))
    for (a, b), (same, wide, high, good, data) in zip(pairs, numbers.batch([], cases, both=True)):
        h, w = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
        assert good and (wide, high) == (3 * w + 16, h) and len(data) == 4 * wide * high
        heat = numpy.frombuffer(data, numpy.uint8).reshape(high, wide, 4)[:, :, [2, 1, 0, 3]]
        assert (heat[:a.shape[0], :a.shape[1]] == a).all() and (heat[:b.shape[0], w + 8:w + 8 + b.shape[1]] == b).all()
        third = heat[:, 2 * w + 16:, :3]
        wrong, smooth = (third == (220, 20, 60)).all(2), (third == (255, 215, 0)).all(2)
        grey = (third[:, :, 0] == third[:, :, 1]) & (third[:, :, 1] == third[:, :, 2]) & (third[:, :, 0] >= 200)
        assert (wrong | smooth | grey).all()
        if a.shape == b.shape:
            (_, _, _, _, marks, _), = compare([(a[:, :, :3], b[:, :, :3])], TOLERANT)
            assert (wrong == (marks == 3)).all() and (smooth == (marks == 2)).all()
        else:
            assert not same and wrong.any()
    print(f"heat: {len(pairs)} pictures of three parts")


def check_files() -> None:
    """The same pixels are the same bytes, and nothing that is called a picture does any harm"""
    random = numpy.random.default_rng(6)
    plain = [numpy.dstack([a, numpy.full(a.shape[:2], 255, numpy.uint8)])[:, :, [2, 1, 0, 3]] for a, _ in (pictures(random) for _ in range(20))]
    files = [data for *_, data in numbers.batch([], [(11, p.shape[1], p.shape[0], p.tobytes()) for p in plain for _ in range(2)], both=True)]
    assert files[::2] == files[1::2]
    for p, data, (good, w, h, _, back) in zip(plain, files[::2], numbers.batch([], [(12, f) for f in files[::2]], both=True)):
        assert good and (h, w) == p.shape[:2] and back == p.tobytes()
        assert (numpy.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))[:, :, [2, 1, 0, 3]] == p).all()
    hurt = []
    for _ in range(count(5000)):
        one = bytearray(files[int(random.integers(len(files)))])
        for _ in range(int(random.integers(1, 5))):
            one[int(random.integers(len(one)))] = int(random.integers(256))
        hurt.append((12, bytes(one[:int(random.integers(len(one) + 1))] if random.random() < 0.3 else one)))
    numbers.batch([], hurt, both=True)
    print(f"files: {len(plain)} pictures as PNG and back, and {len(hurt)} damaged ones")


def main() -> None:
    check_distances()
    check_marks()
    check_alpha()
    check_heat()
    check_files()
    check_time()
    print(f"OK {Path(__file__).name}")


if __name__ == "__main__":
    main()

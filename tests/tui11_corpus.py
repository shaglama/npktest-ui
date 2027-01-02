#!/usr/bin/env python3
"""WP-TUI-05, 13 (AT-TUI-11): pictures that have to count as the same, and pictures that mustn't.

npkrender-fb and npkrender-gpu draw one sheet of texts, edges, shadows, icons and gradients. What they make of it is the same, with room to
spare; and it isn't any more when a button stands one pixel further to the right, a dot of 6 x 6 is missing, letters cover an eighth too much or
too little, edges are mixed in linear light, or a whole picture is taken for linear. The limits of Profile.CrossBackend lie between the two.

Some of the pictures are in tests/corpus/diff, so that the limits are tried without a GPU, too. Where there is lavapipe all are drawn anew.
--write puts new ones there."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from suite import CACHE, Program, ROOT
from house_env import driver, lavapipe
from tui13_pictures import CROSS, TOLERANT, compare
import numpy
from PIL import Image

KEPT = ROOT / "tests/corpus/diff"
SHEETS = "dark-100", "light-100", "contrast-100", "dark-125", "light-150", "dark-200"
IN_FOLDER = "dark-100", "contrast-100", "light-150"
# The two lines of letters stand on these colours and have these: tests/t_corpus.npk
INK = ((0xFE, 0xFD, 0xFC), (0x10, 0x20, 0x30)), ((0x10, 0x14, 0x18), (0xE8, 0xEC, 0xF0))


def light(c):
    c = numpy.asarray(c) / 255
    return numpy.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def encoded(c):
    return 255 * numpy.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def with_other_edges(picture, how):
    """The same sheet with letters whose edges cover something else, or are mixed in another way"""
    picture = picture.copy()
    for paper, ink in INK:
        paper, ink = numpy.array(paper), numpy.array(ink)
        ys, xs = numpy.nonzero((picture == paper).all(2))
        place = slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)
        part = picture[place].astype(float)
        covered = (((part - paper) @ (ink - paper)) / ((ink - paper) @ (ink - paper))).clip(0, 1)
        edge = (covered > 0.004) & (covered < 0.996)
        assert edge.sum() > 2000
        if how == "linear":
            new = encoded(light(paper) + (light(ink) - light(paper)) * covered[..., None])
        else:
            new = paper + (ink - paper) * (covered + how / 8).clip(0, 1)[..., None]
        picture[place] = numpy.rint(numpy.where(edge[..., None], new, part)).clip(0, 255).astype(numpy.uint8)
    return picture


def draw(folder: Path) -> None:
    """All sheets by both: fb/pictures and gpu/pictures"""
    house = Program(ROOT / "tests/house.npk")
    for name, backend in ("fb", "fb"), ("gpu", "lavapipe"):
        (folder / name).mkdir()
        done = subprocess.run([f"{house.prefix}.O2", f"--backend={backend}", "--no-skips"], cwd=folder / name, env=os.environ | {"HOUSE": "corpus", "NPKGUI_DRIVER": str(driver())}, stdout=subprocess.PIPE, text=True, timeout=600)
        assert done.returncode == 0, done.stdout


def check(what: str, sheets, load) -> None:
    for sheet in sheets:
        right, same = load("fb", f"{sheet}.right"), load("gpu", f"{sheet}.right")
        wrong = {"a border moved by a pixel": load("gpu", f"{sheet}.border"), "a missing dot": load("gpu", f"{sheet}.dot"), "an eighth more": with_other_edges(same, 1), "an eighth less": with_other_edges(same, -1),
                 "edges in linear light": with_other_edges(same, "linear"), "all of it taken for linear": numpy.rint(encoded(same / 255)).astype(numpy.uint8)}
        (good, bad, crowd, _, _, more), *others = compare([(right, p) for p in (same, *wrong.values())], CROSS)
        # Half of every limit would have been enough
        assert good and bad == crowd == 0 and more["most_delta"] <= 44 and more["ssim"] >= 995 and abs(more["mean"]) <= 16, (sheet, more)
        for name, (good, bad, crowd, _, _, more) in zip(wrong, others):
            # Each of them is found by more than one limit, or by one twice over
            found = (crowd > 4) + (more["ssim"] < 985) + (abs(more["mean"]) > 64)
            assert not good and found, (sheet, name, bad, crowd, more)
        # Nobody's eye sees what the two do differently, but a golden picture wants every byte
        assert compare([(right, same)], TOLERANT)[0][0] and not compare([(right, same)], 0)[0][0]
    print(f"{what}: {len(sheets)} sheets are the same, and six defects of each are found")


def main() -> None:
    there = lambda folder: lambda who, name: numpy.asarray(Image.open(folder / who / "pictures" / f"{name}.png").convert("RGB"))
    kept = lambda who, name: numpy.asarray(Image.open(KEPT / f"{name}.{who}.png").convert("RGB"))
    if not lavapipe():
        check("tests/corpus/diff", IN_FOLDER, kept)
        print("SKIPPED: lavapipe isn't installed, so nothing was drawn anew")
    else:
        (CACHE / "tmp").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE / "tmp") as name:
            folder = Path(name)
            draw(folder)
            check("drawn just now", SHEETS, there(folder))
            if sys.argv[1:] == ["--write"]:
                shutil.rmtree(KEPT, ignore_errors=True)
                KEPT.mkdir(parents=True)
                for sheet in IN_FOLDER:
                    for who, kind in ("fb", "right"), ("gpu", "right"), ("gpu", "border"), ("gpu", "dot"):
                        shutil.copy(folder / who / "pictures" / f"{sheet}.{kind}.png", KEPT / f"{sheet}.{kind}.{who}.png")
                mesa = subprocess.run(["dpkg-query", "-W", "-f=${Version}", "mesa-vulkan-drivers"], stdout=subprocess.PIPE, text=True).stdout or "unknown"
                (KEPT / "ABOUT.txt").write_text(f"Made by tests/tui11_corpus.py --write: `fb` is npkrender-fb, `gpu` npkrender-gpu on lavapipe of Mesa {mesa}.\n")
        check("tests/corpus/diff", IN_FOLDER, kept)
    print(f"OK {Path(__file__).name}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""The runner, with the suite of tests/t_trouble.npk in which most tests fail, each in its own way, and the program npktest-ui
(AT-TUI-12, 19, 22, 25): what it says, its exit codes, shards, golden pictures, one that crashes and one that never ends, and that nothing
depends on how many tests run at the same time."""

from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ElementTree

from suite import CACHE, Program, ROOT, LEVELS
import numpy
from PIL import Image

house = Program(ROOT / "tests/house.npk")
tool = Program(ROOT / "src/bin/npktest_ui_cli.npk")
TESTS = ["good", "wrong", "trap", "endless", "left out", "ends early", "loud", "golden", "random", "hostile <b>&\"'", *(f"case {i}" for i in range(1, 10))]
WANTED = {"wrong": "failed", "trap": "crashed", "endless": "timed out", "left out": "skipped", "ends early": "crashed", "loud": "failed", "golden": "failed", "random": "failed", "hostile <b>&\"'": "failed"}
ESCAPES = [c for c in map(chr, range(0xA0)) if c not in "\n" and (ord(c) < 32 or ord(c) >= 127)] + list("\u202a\u202b\u202d\u202e\u2066\u2067\u2068")


def run(folder: Path, *args, level: str = "O2", suite: str = "trouble", **env) -> tuple[int, str]:
    """The exit code and what was printed. Nothing of this process's CI setting reaches the program but by `env`"""
    clean = {k: v for k, v in os.environ.items() if k != "CI"}
    done = subprocess.run([f"{house.prefix}.{level}", *args], cwd=folder, env={**clean, "HOUSE": suite, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    return done.returncode, done.stdout.decode()


def npktest_ui(folder: Path, *args) -> tuple[int, str]:
    done = subprocess.run([f"{tool.prefix}.O2", *map(str, args)], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    return done.returncode, done.stdout.decode()


def files(folder: Path) -> dict[str, bytes]:
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def check_reports(folder: Path) -> None:
    """The same for one test at a time and for eight, and for both levels of the compiler"""
    def one(how):
        level, jobs = how
        own = folder / f"{level}-{jobs}"
        own.mkdir()
        said = run(own, f"--jobs={jobs}", "--timeout-ms=4000", "--deterministic-report", "--junit=out.xml", "--json=out.json", level=level)
        return said, files(own)
    with ThreadPoolExecutor(3) as pool:
        runs = list(pool.map(one, [("O2", 1), ("O2", 8), ("O0", 4)]))
    (code, said), made = runs[0]
    for other, its in runs[1:]:
        assert other == (code, said), "what is said depends on the number of jobs"
        assert its.keys() == made.keys() and not [n for n in made if made[n] != its[n]], [n for n in made if made[n] != its.get(n)]
    assert code == 1 and "10 passed, 8 failed, 1 skipped" in said, said
    assert "--accept" not in said and not [c for c in ESCAPES if c in said], "control characters come through"
    found = json.loads(made["out.json"])
    assert [t["name"] for t in found["tests"]] == TESTS and {t["name"]: t["result"] for t in found["tests"] if t["result"] != "passed"} == WANTED
    assert (found["passed"], found["failed"], found["skipped"], found["crashed"], found["timed_out"]) == (10, 5, 1, 2, 1)
    root = ElementTree.fromstring(made["out.xml"])
    cases = root.findall("testsuite/testcase")
    assert [c.get("name") for c in cases] == TESTS and root.find("testsuite").attrib == {"name": "trouble", "tests": "19", "failures": "5", "errors": "3", "skipped": "1"}
    kinds = {c.get("name"): c[0].tag for c in cases if len(c)}
    assert kinds == {n: {"failed": "failure", "skipped": "skipped"}.get(w, "error") for n, w in WANTED.items()}, kinds
    # Each failure has what is needed to look into it, and no name of a test leads out of the folder
    kept = {n for n in made if n.startswith("test-results/")}
    assert kept == {f"test-results/trouble.{n}.{end}" for n in ("wrong", "loud", "random") for end in ("md", "npkreplay")} | {
        f"test-results/trouble.{n}.{end}" for n in ("golden", "hostile__b____") for end in ("md", "npkreplay", "png")}, kept
    report = made["test-results/trouble.hostile__b____.md"].decode()
    assert report.startswith("# trouble: hostile &lt;b&gt;&amp;") and not [c for c in ESCAPES if c in report]
    plain = [line for line in report.splitlines() if not line.startswith("    ")]
    assert not [line for line in plain if "<script>" in line or "](javascript" in line], plain
    print("reports: the same for 1, 4 and 8 jobs and for both levels of the compiler")


def check_command_line(folder: Path) -> None:
    assert run(folder, "--list") == (0, "\n".join(TESTS) + "\n")
    assert run(folder, "--list", "--filter=*1*") == (0, "case 1\n")
    code, said = run(folder, "--filter=case*")
    assert code == 0 and "trouble: 9 passed, 0 failed, 0 skipped" in said, said
    assert run(folder, "--filter=left*")[0] == 0 and run(folder, "--filter=left*", "--no-skips")[0] == 3
    assert run(folder, "--filter=nothing like this")[0] == 0
    for odd in "--shard=3/3", "--shard=x", "--jobs=0", "--nonsense", "--seed=xyz", "--backend=x", "--wcag=b", "--timeout-ms=-1", "case 1", "--only=unheard of":
        code, said = run(folder, odd)
        assert code == 2 and said, (odd, code, said)
    assert run(folder, "--help")[0] == 0 and "--filter" in run(folder, "--help")[1]
    for n in range(1, 8):
        parts = [run(folder, "--list", f"--shard={i}/{n}")[1].splitlines() for i in range(n)]
        assert sorted(sum(parts, [])) == sorted(TESTS), n
    # A failure says its seed, and the same seed is the same failure
    one, same, other = (run(folder, "--filter=random", "--deterministic-report", f"--seed={s}", "--here")[1] for s in ("2a", "2a", "2b"))
    assert one == same != other and "000000000000002a" in one, one
    print("command line: names, shards, seeds and exit codes")


def check_time(folder: Path) -> None:
    """One that never ends is ended, and a runner that is killed leaves nobody behind"""
    began = time.monotonic()
    code, said = run(folder, "--filter=e*", "--timeout-ms=500", "--jobs=2")
    assert code == 1 and "it wasn't over after 500 ms" in said and time.monotonic() - began < 5, said
    for how in signal.SIGTERM, signal.SIGKILL:
        runner = subprocess.Popen([f"{house.prefix}.O2", "--filter=endless"], cwd=folder, env={**os.environ, "HOUSE": "trouble"}, stdout=subprocess.DEVNULL)
        children = Path(f"/proc/{runner.pid}/task/{runner.pid}/children")
        until = time.monotonic() + 20
        while not (found := children.read_text().split()) and time.monotonic() < until:
            time.sleep(0.01)
        # Until it's the test that runs, and not yet the runner's copy
        while "--only" not in Path(f"/proc/{found[0]}/cmdline").read_text() and time.monotonic() < until:
            time.sleep(0.01)
        time.sleep(0.3)
        runner.send_signal(how)
        runner.wait()
        while Path(f"/proc/{found[0]}").exists() and "State:\tZ" not in Path(f"/proc/{found[0]}/status").read_text():
            assert time.monotonic() < until, "a test goes on without its runner"
            time.sleep(0.01)
    print("time: what never ends is ended, and ends with its runner")


def check_goldens(folder: Path) -> None:
    golden = lambda *args, **env: run(folder, "--filter=golden", "--deterministic-report", *args, **env)
    store = folder / "goldens"
    first, second = (f"trouble/golden/{n}@120-dark.png" for n in ("first", "second"))
    code, said = golden()
    assert code == 1 and "there is no golden picture yet" in said and {n for n in files(store)} == {f".pending/{first}", f".pending/{first[:-4]}.tsv"}, files(store).keys()
    # Where CI is set nothing is ever taken by itself
    before = files(store)
    code, said = golden("--update-goldens", CI="true")
    assert code == 2 and files(store) == before, said
    code, said = npktest_ui(folder, "goldens", "pending")
    assert code == 0 and first in said and second not in said
    code, said = npktest_ui(folder, "goldens", "accept", "trouble/*")
    assert code == 0 and "1 golden pictures are new" in said and set(files(store)) == {first, "MANIFEST.tsv"}, said
    assert golden()[0] == 1 and npktest_ui(folder, "goldens", "accept")[0] == 0 and golden()[0] == 0
    made = files(store)
    assert set(made) == {first, second, "MANIFEST.tsv"} and made["MANIFEST.tsv"].count(b"\n") == 2 + made["MANIFEST.tsv"].startswith(b"#")
    # The same pixels are the same bytes, whoever draws them
    for path in first, second:
        (store / path).unlink()
    (store / "MANIFEST.tsv").unlink()
    code, said = golden("--update-goldens", level="O0")
    assert code == 0 and files(store) == made, said
    assert npktest_ui(folder, "goldens", "check") == (0, "all 2 are as the list says\n") and len(npktest_ui(folder, "goldens", "list")[1].splitlines()) == 2

    # Another picture is a failure, which touches nothing but .pending
    code, said = golden(TROUBLE_N="1")
    now = files(store)
    heat = f".pending/{first[:-4]}.heat.png"
    assert code == 1 and {n: b for n, b in now.items() if not n.startswith(".pending")} == made and set(now) - set(made) == {f".pending/{first}", f".pending/{first[:-4]}.tsv", heat}, said
    picture = numpy.asarray(Image.open(io.BytesIO(now[heat])).convert("RGB"))
    was, is_now = (numpy.asarray(Image.open(io.BytesIO(b)).convert("RGB")) for b in (made[first], now[f".pending/{first}"]))
    w = was.shape[1]
    assert picture.shape[1] == 3 * w + 16 and (picture[:, :w] == was).all() and (picture[:, w + 8:2 * w + 8] == is_now).all()
    third = picture[:, 2 * w + 16:]
    assert (third == (220, 20, 60)).all(2).any()
    grey = (third.max(2) - third.min(2)) == 0
    assert grey[(was == is_now).all(2)].all()
    replay = (folder / "test-results/trouble.golden.npkreplay")
    code, said = npktest_ui(folder, "show", replay, f"--pictures={folder / 'pictures'}")
    assert code == 0 and "trouble: golden" in said, said
    shown = files(folder / "pictures")
    assert any((numpy.asarray(Image.open(io.BytesIO(b)).convert("RGB")) == was).all() for n, b in shown.items() if "golden" in n) and len(shown) == 2, shown.keys()

    # It is refused, and then it is taken: one line and one picture are others
    assert npktest_ui(folder, "goldens", "refuse", first)[0] == 0 and files(store) == made
    golden(TROUBLE_N="1")
    assert npktest_ui(folder, "goldens", "accept", first)[0] == 0
    after = files(store)
    lines = lambda b: b["MANIFEST.tsv"].splitlines()
    assert sum(a != b for a, b in zip(lines(made), lines(after), strict=True)) == 1 and after[second] == made[second] and after[first] != made[first] and set(after) == set(made)

    # What no test asks for any more, what is damaged, and what isn't there
    assert golden("--orphans")[0] == 2, "only a whole run knows what nobody asks for"
    code, said = run(folder, "--orphans", "--timeout-ms=3000", TROUBLE_LESS="1", TROUBLE_N="1")
    assert code == 1 and f"no test asks for {second}" in said and f"asks for {first}" not in said, said
    (store / second).write_bytes(after[first])
    (store / first).unlink()
    code, said = npktest_ui(folder, "goldens", "check")
    assert code == 1 and "2 of 2 aren't" in said and "isn't there" in said and "isn't the picture that the list says" in said, said
    # Links aren't followed, neither to read nor to write: not one in the place of a picture, and not one in the place of a folder
    elsewhere = folder / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "picture.png").write_bytes(made[first])
    (store / first).symlink_to(elsewhere / "picture.png")
    code, said = golden()
    assert code == 1 and "nobody can say where" in said and "0 x 0" not in said, said
    for what in "a picture", "a folder":
        if what == "a folder":
            shutil.rmtree(store / "trouble/golden")
            (store / "trouble/golden").symlink_to(elsewhere)
        code, said = golden("--update-goldens")
        assert code == 1 and "some couldn't be taken" in said and files(elsewhere) == {"picture.png": made[first]}, f"{what}: {said}"
    print("goldens: missing, pending, accepted, refused, different, left over and damaged")


def check_tool(folder: Path) -> None:
    random = numpy.random.default_rng(1)
    picture = numpy.full((40, 60, 3), 250, numpy.uint8)
    picture[10:20, 10:30] = (20, 80, 200)
    other = numpy.roll(picture, 1, 1)
    for name, pixels in ("a", picture), ("b", other):
        Image.fromarray(pixels).save(folder / f"{name}.png")
    (folder / "no.png").write_bytes(bytes(random.integers(0, 256, 500, numpy.uint8)))
    assert npktest_ui(folder, "compare", "a.png", "a.png")[0] == 0
    code, said = npktest_ui(folder, "compare", "a.png", "b.png", "--profile=tolerant", "--out=heat.png")
    assert code == 1 and Image.open(folder / "heat.png").size == (3 * 60 + 16, 40), said
    code, said = npktest_ui(folder)
    assert code == 2 and "npktest-ui help" in said, said
    code, said = npktest_ui(folder, "help")
    assert code == 0 and "goldens accept" in said and "compare" in said, said
    for args, wanted in (("compare", "a.png"), 2), (("compare", "a.png", "no.png"), 1), (("compare", "a.png", "b.png", "--profile=x"), 2), (("dance",), 2), (("goldens", "dance"), 2), (("show",), 2), (("show", "a.png"), 1), \
            (("show", "nowhere"), 1), (("--odd",), 2), (("goldens", "accept", "a", "b"), 2):
        code, said = npktest_ui(folder, *args)
        assert code == wanted and said, (args, code, said)
    print("npktest-ui: compare, show and what nobody understands")


def main() -> None:
    (CACHE / "tmp").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE / "tmp") as folder:
        for i, check in enumerate((check_command_line, check_reports, check_time, check_goldens, check_tool)):
            own = Path(folder) / str(i)
            own.mkdir()
            check(own)
    print(f"OK {Path(__file__).name}")


if __name__ == "__main__":
    main()

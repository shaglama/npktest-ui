#!/usr/bin/env python3
"""The suite of this repository, tests/house.npk, in which the harness tries itself on small windows and on the gallery of npkgui
(AT-TUI-02..08, 12, 14..20, 22, 23). It runs twice: as it comes, and without optimization where there are no fonts, no home, no display, no
network and only 64 MiB of /dev/shm. Both have to say the same, to the byte, and every golden picture is the same there, too.

Then without lavapipe, which has to be said; and with somebody who watches, by a socket that is nobody else's."""

from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import socket
import stat
import struct
import subprocess
import tempfile
import time

from suite import CACHE, Program, ROOT
from house_env import driver, lavapipe
import numpy
from PIL import Image

house = Program(ROOT / "tests/house.npk")
tool = Program(ROOT / "src/bin/npktest_ui_cli.npk")
NEEDED = {"NPKGUI_DATA_DIR": os.environ["NPKGUI_DATA_DIR"], "NPKGUI_DRIVER": str(driver()), "LC_ALL": "C.UTF-8", "PATH": "/usr/bin:/bin"}
# Only what this process and its children see is changed
BARE = """for folder in /etc/fonts /usr/share/fonts /usr/local/share/fonts /run /tmp/.X11-unix; do [ ! -d $folder ] || mount -t tmpfs none $folder || exit 70; done
mount -t tmpfs -o size=64M none /dev/shm || exit 70
"$@"
code=$?
[ -z "$(ls -A /dev/shm)" ] || { echo "something is left in /dev/shm"; exit 71; }
exit $code"""


def check_all(folder: Path) -> None:
    bare = ["unshare", "-Urmn", "bash", "-c", BARE, "bash"]
    if subprocess.run([*bare, "true"], capture_output=True).returncode:
        print("SKIPPED: nobody may make a room without fonts here, so the second run has what the first one has")
        bare = []
    jobs = max(2, min(8, os.cpu_count() // 2))

    def one(level: str, jobs: int, around: list[str]):
        own = folder / level
        command = [f"{house.prefix}.{level}", f"--jobs={jobs}", "--timeout-ms=900000", "--deterministic-report", "--orphans", f"--results={own}/results", f"--junit={own}/out.xml", f"--json={own}/out.json"]
        own.mkdir()
        done = subprocess.run([*around, *command], cwd=ROOT, env=NEEDED, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert done.returncode == 0, f"{level}: exit code {done.returncode}\n{done.stdout}"
        return done.stdout, [(own / name).read_bytes() for name in ("out.xml", "out.json")]
    with ThreadPoolExecutor(2) as pool:
        plain, other = pool.map(lambda how: one(*how), (("O2", jobs, []), ("O0", jobs + 1, bare)))
    assert plain == other, "\n".join(a for a, b in zip(plain[0].splitlines(), other[0].splitlines()) if a != b)
    tests = json.loads(plain[1][1])["tests"]
    left_out = [t["name"] for t in tests if t["result"] == "skipped"]
    assert not left_out or not lavapipe(), left_out
    assert "no test asks for" not in plain[0], plain[0]
    print(f"{len(tests)} tests, {len(left_out)} left out: the same for both levels, {'and where there is nothing' if bare else 'both here'}")


def check_without_lavapipe(folder: Path) -> None:
    command = [f"{house.prefix}.O2", "--filter=drawing: b*", f"--results={folder}/none"]
    for gone in {"NPKTEST_LAVAPIPE": "/nowhere/lvp_icd.json"}, {"NPKGUI_DRIVER": "/nowhere/npkvk_drv"}:
        done = subprocess.run(command, cwd=ROOT, env=NEEDED | gone, stdout=subprocess.PIPE, text=True, timeout=60)
        assert done.returncode == 0 and done.stdout.count("SKIPPED: ") == 2 and "0 failed, 2 skipped" in done.stdout, done.stdout
        done = subprocess.run([*command, "--no-skips"], cwd=ROOT, env=NEEDED | gone, stdout=subprocess.PIPE, text=True, timeout=60)
        assert done.returncode == 3, done.stdout
    print("without lavapipe or the helper: two tests are left out, and say so")


def messages(s: socket.socket):
    f = s.makefile("rb")
    while head := f.read(16):
        tag, zero, size = struct.unpack("<4sIQ", head)
        assert zero == 0
        yield tag, f.read(size)


def check_watching(folder: Path) -> None:
    door = folder / "door"
    suite = subprocess.Popen([f"{house.prefix}.O2", "--here", "--filter=clock: frames", f"--watch={door}", f"--results={folder}/seen"], cwd=ROOT, env=NEEDED, stdout=subprocess.PIPE, text=True)
    until = time.monotonic() + 30
    while not door.exists():
        assert suite.poll() is None and time.monotonic() < until, suite.stdout.read()
        time.sleep(0.001)
    there = door.stat()
    assert stat.S_ISSOCK(there.st_mode) and stat.S_IMODE(there.st_mode) == 0o600, oct(there.st_mode)
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(str(door))
        # What a viewer says changes nothing
        s.sendall(b"goldens accept\n" * 100)
        seen = []
        for tag, data in messages(s):
            if not seen:
                # No door to any network
                files = [os.readlink(f) for f in Path(f"/proc/{suite.pid}/fd").iterdir()]
                sockets = {f[8:-1] for f in files if f.startswith("socket:")}
                open_to_all = {line.split()[9] for name in ("tcp", "tcp6", "udp", "udp6") for line in Path(f"/proc/net/{name}").read_text().splitlines()[1:]}
                assert sockets and not sockets & open_to_all
            seen.append(tag)
            if tag == b"FRAM" and seen.count(tag) < 4:
                at, number = struct.unpack_from("<QQ", data)
                assert number >= 1 and data[16:20] == b"qoif" and Image.open(io.BytesIO(data[16:])).size[0] > 100
    assert suite.wait(120) == 0 and seen.count(b"FRAM") > 50 and set(seen) <= {b"TEST", b"FRAM", b"SAID"}, suite.stdout.read()
    assert not door.exists()

    # The program npktest-ui writes what it sees into a folder. Nobody comes in where a file is already
    suite = subprocess.Popen([f"{house.prefix}.O2", "--here", "--filter=clock: frames", f"--watch={door}", f"--results={folder}/seen"], cwd=ROOT, env=NEEDED, stdout=subprocess.PIPE, text=True)
    while not door.exists():
        assert suite.poll() is None and time.monotonic() < until + 60
        time.sleep(0.001)
    done = subprocess.run([f"{tool.prefix}.O2", "watch", door, f"--pictures={folder / 'pictures'}"], stdout=subprocess.PIPE, text=True, timeout=120)
    assert done.returncode == 0 and suite.wait(120) == 0, done.stdout
    pictures = sorted((folder / "pictures").glob("*.png"))
    assert pictures and numpy.asarray(Image.open(pictures[0]).convert("RGB")).std() > 1, done.stdout
    door.write_text("something")
    done = subprocess.run([f"{house.prefix}.O2", "--here", "--filter=clock: order", f"--watch={door}"], cwd=ROOT, env=NEEDED, stdout=subprocess.PIPE, text=True, timeout=60)
    assert done.returncode == 2 and door.read_text() == "something", done.stdout
    print(f"watching: {len(seen)} messages by a socket of 0600, {len(pictures)} pictures, and no network")


def main() -> None:
    (CACHE / "tmp").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE / "tmp") as name:
        check_without_lavapipe(Path(name))
        check_watching(Path(name))
        check_all(Path(name))
    print(f"OK {Path(__file__).name}")


if __name__ == "__main__":
    main()

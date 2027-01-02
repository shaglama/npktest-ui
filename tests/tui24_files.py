#!/usr/bin/env python3
"""Files that come from somewhere else (AT-TUI-19, 20, 24): .npkreplay files that are damaged, hostile or newer, and folders with links and
`..` in them. Also the numbers and the patterns that files are made of.

The .npkreplay files are written here, in Python, by what src/fuzz_replay/replay_format.npk says at its top, and read by the library."""

import fnmatch
import os
from pathlib import Path
import struct
import sys
import tempfile

from suite import CACHE, Program, count, enum, spread, ROOT
import numpy
from xxhash import xxh64_intdigest as xxh64

numbers = Program(ROOT / "tests/numbers.npk")
FAULTS = {name: i for i, name in enumerate(enum("ReplayFault", "fuzz_replay/replay_format.npk"))}
CONF = b"width 640\nheight 480\nscale 120\nrefresh 60\ntheme 1\nseed 1f\nsuite a\ntest b\nfonts ff\nlater something\n"


def variable(v: int) -> bytes:
    """Seven bits in a byte, and the sign in the lowest one"""
    v = (-v - 1) * 2 + 1 if v < 0 else v * 2
    out = b""
    while v > 127:
        out, v = out + bytes([v & 127 | 128]), v >> 7
    return out + bytes([v])


def step(kind: int, later=0, atom=0, x=0, y=0, a=0, b=0, c=0, text=b"") -> bytes:
    rest = b"".join(map(variable, (later, atom, x, y, a, b, c))) + text
    return variable(kind) + variable(len(rest)) + rest


def section(tag: bytes, plain: bytes, packed: bytes | None = None, length: int | None = None, total: int | None = None) -> bytes:
    here = plain if packed is None else packed
    head = struct.pack("<4sIQQQ", tag, packed is not None, len(here), len(plain) if length is None else length, xxh64(plain) if total is None else total)
    return head + here + bytes(-len(here) % 8)


def bundle(*sections: bytes, version=1, steps=1, flags=0, many: int | None = None) -> bytes:
    head = struct.pack("<8sHHIII", b"NPKRPLY", version, steps, flags, len(sections) if many is None else many, 0)
    return head + struct.pack("<Q", xxh64(head)) + b"".join(sections)


def stored(plain: bytes) -> bytes:
    """An LZ4 frame, by its format: blocks that aren't made smaller"""
    from xxhash import xxh32_intdigest as xxh32
    head = b"\x60\x70"          # version 1, blocks of their own, up to 4 MiB each
    return b"\x04\x22\x4d\x18" + head + bytes([xxh32(head) >> 8 & 255]) + b"".join(
        struct.pack("<I", len(part) | 1 << 31) + part for part in (plain[i:i + (4 << 20)] for i in range(0, len(plain), 4 << 20))) + bytes(4)


STEPS = step(1, 5, 1, 640, 640) + step(2, 0, 0, 640, 640, 1) + step(3, 9, 0, 640, 640, 1) + step(8, 0, 1, text="é".encode()) + step(25, 0, 1, a=16666) + step(4, 1, 1, a=-640, b=64, c=256)
FRAMES = struct.pack("<QQQ", 16666, 3, 7) + struct.pack("<QQQ", 33333, 6, 8)
PARTS = {b"CONF": CONF, b"EVNT": STEPS, b"HASH": FRAMES, b"FAIL": b"expected\n5\none is two\n", b"ACCS": b"window\n", b"REPR": b"step frame\n",
         b"FRAM": variable(0) + variable(3) + b"abc" + variable(2) + variable(0)}
GOOD = bundle(*(section(tag, plain) for tag, plain in PARTS.items()))


def read(files: list[bytes], both: bool = True) -> list[tuple]:
    """[(fault, steps, frames, bytes of pictures, what was wrong)]"""
    return numbers.batch([], [(6, f) for f in files], both=both)


def check_kinds() -> None:
    """Each thing that can be wrong has its own name"""
    def parts(**other):
        return [section(tag, other.get(tag.decode(), plain)) for tag, plain in PARTS.items()]
    first, rest = section(b"CONF", CONF), parts()[1:]
    huge = struct.pack("<4sIQQQ", b"EVNT", 1, 16, 1 << 40, 0) + bytes(16)
    wide = struct.pack("<4sIQQQ", b"EVNT", 1, 16, 1 << 28, 0) + bytes(16)
    twice = step(8, text=b"x") * 9
    cases = [
        ("None", GOOD), ("None", bundle(*(section(t, p, stored(p)) for t, p in PARTS.items()))), ("None", bundle(*parts(), flags=1)),
        # What nobody knows is left alone: a section, and a line of the configuration
        ("None", bundle(section(b"SOON", b"from a later version"), *parts())), ("None", bundle(*parts(), section(b"SOON", b"", b"\1\2\3", 1 << 60, 5))),
        ("None", bundle(*parts(CONF=b""))), ("None", bundle(*parts(EVNT=b"", HASH=b""))),
        ("NotOne", b""), ("NotOne", b"NPKRPL"), ("NotOne", b"PNG" + GOOD[3:]), ("NotOne", GOOD[:7] + b"1" + GOOD[8:]),
        ("Version", bundle(*parts(), version=2)), ("Version", bundle(*parts(), version=0)), ("Version", bundle(*parts(), version=65535)),
        ("StepsVersion", bundle(*parts(), steps=2)), ("StepsVersion", bundle(*parts(), steps=0)),
        ("Cut", GOOD[:20]), ("Cut", GOOD[:40]), ("Cut", bundle(*parts(), many=8)), ("Cut", bundle(many=1 << 31)), ("Cut", bundle(first, section(b"EVNT", STEPS)[:-8])),
        ("Cut", bundle(struct.pack("<4sIQQQ", b"CONF", 0, 1 << 63, 1 << 63, 0))), ("Cut", bundle(struct.pack("<4sIQQQ", b"CONF", 0, (1 << 64) - 1, 8, 0))),
        ("Sum", GOOD[:24] + bytes(8) + GOOD[32:]), ("Sum", bundle(first[:-1] + b"x" if len(CONF) % 8 == 0 else first[:40] + b"x" + first[41:], *rest)),
        ("Sum", bundle(section(b"CONF", CONF, stored(CONF), total=1), *rest)),
        ("TooLarge", bundle(first, huge)), ("Packed", bundle(first, wide)), ("TooLarge", bundle(section(b"CONF", CONF, length=(1 << 28) + 1), *rest)),
        ("Packed", bundle(section(b"CONF", CONF, b"no frame at all"), *rest)), ("Packed", bundle(section(b"CONF", CONF, stored(CONF), len(CONF) - 1), *rest)),
        ("Packed", bundle(section(b"CONF", CONF, stored(CONF), len(CONF) + 1), *rest)), ("Packed", bundle(section(b"CONF", CONF, stored(CONF) + b"more"), *rest)),
        ("Packed", bundle(section(b"CONF", CONF, stored(CONF)[:-4]), *rest)),
        ("Wrong", bundle(section(b"CONF", CONF, length=5), *rest)), ("Wrong", bundle(first, first, *rest)),
        *(("Wrong", bundle(*parts(CONF=line))) for line in (b"width 0\n", b"width 9000\n", b"width -5\n", b"width x\n", b"scale 1\n", b"theme 3\n", b"backend 7\n", b"seed 0x1\n", b"seed 11111111111111111\n",
                                                            b"refresh 0\n", b"alone\n", b"\n", b"width 99999999999999999999\n")),
        *(("Wrong", bundle(*parts(EVNT=steps))) for steps in (step(0), step(31), step(-1), step(1)[:-1], step(1) + b"\x80", step(1, -1), step(1, 1 << 62), step(25, a=-1), step(25, a=1 << 40), step(14, a=0, b=5),
                                                              step(14, a=5, b=9000), step(15, a=7), step(1, x=1 << 31), step(21, b=300), step(1, atom=-2), variable(1) + variable(6) + bytes(6), variable(1) + variable(1 << 50),
                                                              b"\xff" * 10 + b"\1", step(1, 3600000000, 1) * 30)),
        ("Wrong", bundle(*parts(HASH=FRAMES[:-1]))), ("Wrong", bundle(*parts(HASH=struct.pack("<QQQ", 1 << 62, 0, 0)))), ("Wrong", bundle(*parts(FAIL=b"\n5\nx"))), ("Wrong", bundle(*parts(FAIL=b"rule\nfive\nx"))),
        ("Wrong", bundle(*parts(FAIL=b"rule"))), ("Wrong", bundle(*parts(FRAM=variable(1) + variable(5) + b"abc"))), ("Wrong", bundle(*parts(FRAM=variable(-1) + variable(0)))), ("Wrong", bundle(*parts(FRAM=b"\x80"))),
        ("TooLarge", bundle(*parts(EVNT=step(8, text=bytes((1 << 20) + 1))))),
        ("Missing", bundle()), ("Missing", bundle(first)), ("Missing", bundle(first, rest[0])), ("Missing", bundle(*rest)),
    ]
    names = list(FAULTS)
    for i, ((wanted, _), (fault, steps, frames, pictures, said)) in enumerate(zip(cases, read([f for _, f in cases]))):
        assert names[fault] == wanted, f"case {i}: {names[fault]} instead of {wanted}"
        assert fault or i > 4 or (steps, frames, pictures, said) == (6, 2, len(PARTS[b"FRAM"]), b"one is two\n"), (i, steps, frames, pictures, said)
        assert not fault or (steps, frames, pictures, said) == (0, 0, 0, b""), "nothing of a damaged file is given"
    missing = set(FAULTS) - {wanted for wanted, _ in cases}
    assert not missing, missing
    many = step(1) * 1_000_001
    (fault, *_), = read([bundle(first, section(b"EVNT", many), section(b"HASH", b""))], both=False)
    assert names[fault] == "TooLarge"
    print(f"kinds: {len(cases)} files with {len(FAULTS) - 1} kinds of faults")


def check_cuts() -> None:
    """Cut after each byte there is a fault, but where only the zeros after the last section are missing"""
    made = (ROOT / "tests/assets/version1.npkreplay").read_bytes()
    for whole in GOOD, made:
        end = len(whole) - 8
        for n, (fault, *_) in enumerate(read([whole[:n] for n in range(len(whole))])):
            assert fault or n > end, f"cut after {n} of {len(whole)}"
    print(f"cuts: after each of {len(GOOD)} and {len(made)} bytes")


def hurt(seed: int) -> list[bytes]:
    """Files with some bytes that are others, and sums that are right again in most of them, so that they aren't found out at once"""
    random = numpy.random.default_rng(seed)
    made = (ROOT / "tests/assets/version1.npkreplay").read_bytes()
    out = []
    for _ in range(count(5000)):
        whole = bytearray(GOOD if random.random() < 0.6 else made)
        at, places = 32, []
        while at + 32 <= len(whole):
            _, packed, here, plain, _ = struct.unpack_from("<4sIQQQ", whole, at)
            places.append((at, packed, here))
            at += 32 + (here + 7 & ~7)
        start, packed, here = places[int(random.integers(len(places)))]
        for _ in range(int(random.integers(1, 4))):
            where = int(random.integers(start, start + 32 + here)) if random.random() < 0.8 else int(random.integers(len(whole)))
            whole[where] = int(random.choice([0, 1, 127, 128, 255, whole[where] ^ 1 << int(random.integers(8)), int(random.integers(256))]))
        if random.random() < 0.1:
            del whole[int(random.integers(len(whole))):]
        elif random.random() < 0.9:
            whole[24:32] = struct.pack("<Q", xxh64(bytes(whole[:24])))
            if not packed:
                whole[start + 24:start + 32] = struct.pack("<Q", xxh64(bytes(whole[start + 32:start + 32 + here])))
        out.append(bytes(whole))
    return out


def check_mutations() -> None:
    def run(seed: int):
        return numpy.bincount([fault for fault, *_ in read(hurt(seed), both=seed < 2)], minlength=len(FAULTS))
    total = sum(spread(run, list(range(20))))
    assert total.sum() == 20 * count(5000) and total[0] > 0 and (total > 0).sum() >= 8, total
    print("mutations: " + ", ".join(f"{n} {name}" for name, n in zip(FAULTS, total) if n))


def store(what: int, root, name: str | bytes, rest: str | bytes = b"") -> tuple[int, bytes]:
    data = b"\0".join(s if isinstance(s, bytes) else str(s).encode() for s in (root, name, rest))
    (good, *_, out), = numbers.batch([], [(7, what, data)])
    return good, out


def check_store() -> None:
    """Nothing outside of the folder is read, written, moved or taken away, whatever a name says and whatever lies in it"""
    READ, WRITE, REMOVE, THERE, LIST, MOVE = range(1, 7)
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        outside, root = Path(folder) / "outside", Path(folder) / "root"
        outside.mkdir(), root.mkdir()
        (outside / "secret").write_text("secret")
        (root / "sub").mkdir()
        (root / "sub/plain").write_text("plain")
        (root / "away").symlink_to(outside)
        (root / "near").symlink_to("sub")
        (root / "file").symlink_to(outside / "secret")
        (root / "nowhere").symlink_to(outside / "new")
        os.mkfifo(root / "pipe")
        before = sorted((str(p), p.lstat().st_mtime_ns) for p in Path(folder).rglob("*"))
        odd = ["../outside/secret", "sub/../../outside/secret", "/etc/passwd", str(outside / "secret"), "away/secret", "near/plain", "file", ".", "..", "", "sub//plain", "./sub/plain", "sub/./plain", "sub/",
               "a" * 1025, "/", "sub/..", "nowhere", "pipe", "sub"]
        for name in odd:
            assert store(READ, root, name) == (0, b""), name
            if name not in ("pipe",):
                assert store(WRITE, root, name + ("" if name != "sub" else "/../x"), "mine")[0] == 0, name
            assert store(MOVE, root, "sub/plain", name if name != "sub" else "sub/")[0] == 0, name
            assert store(MOVE, root, name, "taken")[0] == 0 or name == "sub", name
        for name in ("away/secret", "../outside/secret", "near/plain", "sub/../sub/plain"):
            assert store(REMOVE, root, name)[0] == 0 and store(THERE, root, name)[0] == 0
        assert store(LIST, root, "away")[0] == 0 and store(LIST, root, "..")[0] == 0
        assert before == sorted((str(p), p.lstat().st_mtime_ns) for p in Path(folder).rglob("*")), "something has changed"
        listed = dict(line.split(" ", 1)[::-1] for line in store(LIST, root, "")[1].decode().splitlines())
        assert listed == {"sub": "folder", "away": "other", "near": "other", "file": "other", "nowhere": "other", "pipe": "other"}, listed
        # And what is right works
        assert store(READ, root, "sub/plain") == (1, b"plain") and store(WRITE, root, "sub/deep/er/one", "text")[0] == 1
        assert (root / "sub/deep/er/one").read_text() == "text" and store(WRITE, root, "sub/deep/er/one", "other")[0] == 1 and (root / "sub/deep/er/one").read_text() == "other"
        assert store(MOVE, root, "sub/deep/er/one", "new/place")[0] == 1 and (root / "new/place").read_text() == "other" and not (root / "sub/deep/er/one").exists()
        assert store(THERE, root, "new/place")[0] == 1 and store(REMOVE, root, "new/place")[0] == 1 and store(THERE, root, "new/place")[0] == 0
        assert not [p for p in root.rglob(".new-*")]
        # The folder itself may be reached by a link: who runs the tests has chosen it
        (Path(folder) / "link").symlink_to(root)
        assert store(READ, Path(folder) / "link", "sub/plain") == (1, b"plain")
    print(f"store: {len(odd)} names that lead away are refused by the kernel")


def check_numbers() -> None:
    """xoshiro256** from splitmix64, and patterns with a star"""
    full = (1 << 64) - 1
    def model(seed, n):
        state = []
        z = seed
        for _ in range(4):
            z = z + 0x9E3779B97F4A7C15 & full
            x = (z ^ z >> 30) * 0xBF58476D1CE4E5B9 & full
            x = (x ^ x >> 27) * 0x94D049BB133111EB & full
            state.append(x ^ x >> 31)
        turn = lambda v, k: (v << k | v >> 64 - k) & full
        for _ in range(n):
            a, b, c, d = state
            yield turn(b * 5 & full, 7) * 9 & full
            c, d = c ^ a, d ^ b
            state = [a ^ d, b ^ c, c ^ (b << 17 & full), turn(d, 45)]
    for seed in 0, 1, 2 ** 63 - 1:
        (*_, out), = numbers.batch([], [(5, seed, 1000, b"")], both=True)
        assert list(struct.unpack("<1000Q", out)) == list(model(seed, 1000)), seed
    random = numpy.random.default_rng(8)
    pairs = [("".join(random.choice(list("ab/"), int(random.integers(0, 9)))), "".join(random.choice(list("ab/**"), int(random.integers(0, 9))))) for _ in range(count(20000))]
    found = [n for n, *_ in numbers.batch([], [(10, f"{name}\0{like}".encode()) for name, like in pairs], both=True)]
    assert found == [fnmatch.fnmatchcase(name, like) for name, like in pairs] and 0 < sum(found) < len(found)
    (slow, *_), = numbers.batch([], [(10, b"a" * 20000 + b"\0" + b"a*" * 2000 + b"b")])
    assert not slow
    print(f"numbers: as the models have them; {len(pairs)} names and patterns")


def main() -> None:
    check_numbers()
    check_kinds()
    check_cuts()
    check_mutations()
    check_store()
    print(f"OK {Path(__file__).name}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Make src/a11y_audit/srgb_q24_lut.npk: how much light each of the 256 values of an sRGB channel is, with 24 fractional bits, by the
formula of WCAG 2.2 (with 0.04045, as the W3C has corrected it in May 2021). `--check` only says whether the file is as it would be.
"""
import sys
from fractions import Fraction
from decimal import Decimal, getcontext
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src/a11y_audit/srgb_q24_lut.npk"


def light(v: int) -> int:
    getcontext().prec = 50
    c = Decimal(v) / 255
    x = c / Decimal("12.92") if c <= Decimal("0.04045") else ((c + Decimal("0.055")) / Decimal("1.055")) ** Decimal("2.4")
    return int(Fraction(x) * 2**24 + Fraction(1, 2))


def text() -> str:
    rows = [light(v) for v in range(256)]
    lines = ["mod:srgb_q24_lut;", "", "// Made by tools/gen_srgb_q24_lut.py: how much light each value of an sRGB channel is, with 24 fractional bits.",
             "pub fixed int64[256]:LIGHT_OF = ["]
    for i in range(0, 256, 12):
        lines.append("    " + ", ".join(f"{v}i64" for v in rows[i:i + 12]) + ("," if i + 12 < 256 else ""))
    return "\n".join(lines + ["];", ""])


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        same = OUT.read_text() == text()
        print("the table of sRGB is as it should be" if same else f"{OUT} isn't what tools/gen_srgb_q24_lut.py makes")
        sys.exit(0 if same else 1)
    OUT.write_text(text())

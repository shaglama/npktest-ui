#!/usr/bin/env python3
"""WP-TUI-26 (AT-TUI-01, 21): what can be known without running anything.

- NIKOS proves the arithmetic of pictures, contrasts and targets, and what reads the words and numbers of files that others have written.
- None of them works with floating point."""

from pathlib import Path

import suite

program = suite.Program(Path(__file__).with_suffix(".npk"))
program.both()
program.prove("proof_distance", "proof_pictures", "proof_contrast", "proof_targets", "proof_words", "proof_patterns", "proof_numbers", "proof_random", domains="interval")
program.no_floats()
suite.Program(Path(__file__).with_name("numbers.npk")).no_floats()
print(f"OK {Path(__file__).name}")

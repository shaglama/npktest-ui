# What was measured

The numbers behind the gates of the [blueprint](../research/NPKTEST-UI-MASTER-BLUEPRINT.md), section 6, on 2027-01-01, with Mesa 26.2.4, pixelmatch 7.2.0, numpy 2.6.0 and Pillow 13.0.0 on Linux 7.0. Each is asserted by the test that is named;
`tests/check_npktest_ui_plan.py` compares the list of gates with the blueprint. Where a test of `tests/house.npk` is named, `tests/tui02_house.py` runs it, at `-O2` and at `-O0`.

| Gate | Result | Test |
| :--- | :--- | :--- |
| `AT-TUI-01`, `AT-TUI-21` | Everything compiles with `--extra-picky=no-wildx`. NIKOS: eight harnesses with 10,494 checks, and the seed with 656, all `SAFE` | all, `tui21_proofs.py`, `check_npktest_ui_plan.py` |
| `AT-TUI-02` | 1,000 frames a hundred times over: the same times and pixels. Something that goes round by itself, and a caret, don't keep a window from being at rest; a bar that the program moves does, and it is named | `clock: a thousand frames`, `clock: what never ends` |
| `AT-TUI-03` | All 53 tests of the suite, where `/etc/fonts`, `/usr/share/fonts`, `/run` and the sockets of X are empty and there is no network and no `HOME`. Another font than the one of the list is refused | `tui02_house.py`, `drawing: fonts of the test` |
| `AT-TUI-04` | On lavapipe, without a window system, every frame of the seven pages of `npkgui`'s gallery, in three themes and at 100 and 125 %, is the same as the processor's by `CrossBackend`. Without lavapipe, or without `npkvulkan`'s helper, two tests are left out and say so, and with `--no-skips` that is a failure | `drawing: both`, `tui02_house.py` |
| `AT-TUI-05` | 3840 x 2160 by both renderers with 64 MiB of `/dev/shm`, and it is empty afterwards | `drawing: both in 4K`, `tui02_house.py` |
| `AT-TUI-06` | One of 5,000 things is found by its name in 45 us and by a part of it in 105 us (at `-O0` in 270 and 385), once the window has been looked at. Two with the same role and name are both listed | `input: many things` |
| `AT-TUI-07` | Twelve buttons, each clicked in its middle and a pixel inside of its corners, and beside it, at 75, 100, 125, 150, 200 and 300 %. A slider that is dragged and a list that is scrolled come to the same numbers at all of them | `input: scales` |
| `AT-TUI-08` | Words that are composed, changed, taken and given up; chords, keys that repeat, and three that don't exist; the clipboard; fingers; files that are read by a thread; a window whose program asks for another size | `input: writing`, `composing`, `keys`, `fingers`, `files`, `size` |
| `AT-TUI-09` | 1920 x 1080 with 26 of 510 tiles changed: 9.0 ms, and 2.1 ms when nothing changed. The processor of this machine was shared with other work | `tui13_pictures.py` |
| `AT-TUI-10` | 400,064 pairs of colours: at most 0.54 off the formula | `tui13_pictures.py` |
| `AT-TUI-11` | 960 pairs of pictures as pixelmatch 7.2.0 has them: 35,758 pixels of edges, 200,532 wrong ones, and 322 that are too close to the threshold to call. Six sheets drawn anew by both renderers, and three kept ones, are the same by `CrossBackend` with half of every limit; six defects of each are found | `tui13_pictures.py`, `tui11_corpus.py` |
| `AT-TUI-12` | 40 pictures of three parts, also of pictures with other sizes; what a run leaves under `.pending/` and in its report | `tui13_pictures.py`, `tui25_runner.py` |
| `AT-TUI-13` | 365,536 pairs of colours: at most 0.0010 off, and none on the other side of 3, 4.5 or 7. 100,000 colours that let others through. Twelve texts on both sides of each limit | `tui16_rules.py`, `rules: contrast` |
| `AT-TUI-14` | 9 known pairs of targets and 100,000 random ones; eight windows with a pixel more or less | `tui16_rules.py`, `rules: targets` |
| `AT-TUI-15` | 100,000 rings; windows whose focus can't be seen, is covered, half covered, or has a ring that is too thin | `tui16_rules.py`, `rules: focus is seen`, `rules: focus is covered` |
| `AT-TUI-16` | Six windows with a fault of each kind, and the seven pages of `npkgui`'s gallery in three themes, without an exception | `rules: names`, `keyboard`, `waivers`, `gallery: rules in dark`, `light`, `contrast` |
| `AT-TUI-17` | A trace of more than 250 deeds, of which three are the reason, becomes one of five at most; the same for 20 random ones | `traces: shorter`, `every seed`, `none and one`, `flaky`, `another trouble`, `budget` |
| `AT-TUI-18` | The driver is killed, and stopped, before, during and after a frame of a drag, and killed at eight moments up to 12 ms after it began | `drawing: the driver is killed`, `is stopped`, `dies somewhere` |
| `AT-TUI-19` | 20 names that lead away are refused by the kernel; the socket for who watches is 0600, and the process has none of a network; no name in a report does anything | `tui24_files.py`, `tui02_house.py`, `traces: reports` |
| `AT-TUI-20` | The same frames again, from a file, from a scenario and from a file of version 1; the first frame that differs is named | `traces: again`, `as a scenario`, `version 1`, `other pictures` |
| `AT-TUI-22` | The whole suite at `-O2`, and at `-O0` in the empty room: what is said and both reports are the same to the byte. One job and eight say the same, too | `tui02_house.py`, `tui25_runner.py` |
| `AT-TUI-23` | No source but those in `src/runner/` reads a clock. An hour with a caret that blinks has only the frames in which something changes | `scripts/check_time_sources.sh`, `clock: an hour`, `order`, `range`, `runaway`, `a timer` |
| `AT-TUI-24` | 81 files with 9 kinds of faults; two files cut off after each of their 536 and 1,152 bytes; 100,000 damaged ones, of which 24,835 can still be read. 20,000 names and patterns | `tui24_files.py` |
| `AT-TUI-25` | A suite in which most tests fail, each in its own way: exit codes, shards, golden pictures, links in their place, one that crashes and one that never ends | `tui25_runner.py` |

## Found on the way

The harness has found these in `npkgui`, and they are repaired there:

- The titles of a table, the widths of its columns and the card on a canvas could only be used with a pointer, and the code editor never let go of the keyboard.
- The edge of a combo box could hardly be seen, and a row of tabs, the card and the rows of a list had no name.
- What was chosen in a tree was something else after a folder above it had been opened.
- A caret that had stopped blinking still asked for frames.

And in the harness itself, its own tests have found these:

- Somebody who watched a run and had written something into the socket lost the last messages, for the kernel throws them away when something unread is left.
- `--update-goldens` said that some pictures couldn't be taken, and ended as if all was well.
- Where a golden picture was a link, the message spoke of a picture of 0 x 0 pixels.

## Milestones

All 28 work packages are there. `npkterm`, `npkdocview` and the forge test their windows with it.

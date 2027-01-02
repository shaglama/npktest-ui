Model: Neon (plan), Opus 5.6 (as built, 2027-01-01)
Date: 2026-12-27
Project: `npktest-ui` (tests for windows without a screen: a clock of their own, things found by name, golden pictures, rules of WCAG 2.2, random use with shorter traces, recordings of failures)
Target Repository: `https://github.com/shaglama/npktest-ui` (initial commit `8aabfed741bb6eaa07a17d0a8b3d48b8b918e503`, `Apache-2.0`)
Foundation Dependencies: `npkgui` (its API, and the modules that a host of its own needs), `npkrender-scene` (`PORT-RGUI-07`, `PORT-RGUI-11`; `npkrender-fb`, `npkrender-gpu` and `npkvulkan` come with it), `npkimg` (`PORT-IMG-05`, `PORT-IMG-07`), `npkcompress` (`PORT-CMP-10`, XXH64)
Mandate: `safety > correctness > performance > all else` (`100% --extra-picky=no-wildx`, no C library in the process, no floating point, no clock but the test's own, files of strangers that do no harm, NIKOS `SAFE`)
Scope: `28` Work Packages (`WP-TUI-01..28`), `12` Ports, `25` Acceptance Gates

# `npktest-ui` Master Architecture & Parallel Implementation Blueprint

This document describes what was built. Section 3.15 lists where that is not what was planned, and why. Where another repository names something of the plan, section 4 says what it is called now.

## 1. Role

`npktest-ui` is what a program with an `npkgui` window is tested with. The program doesn't know: it describes its window as always, and the harness takes the place of the window system, the desktop, the threads and the clock.

What it is:

1. **A host for one window** (`src/harness`): it has the clock, draws into memory, and writes down every step that is done to the window.
2. **Hands and eyes** (`src/locators`): things are found by what a screen reader is told of them, and used by pointer, keys, touch, input methods and the desktop around them. The same as text is a scenario.
3. **A judge of pictures** (`src/perceptual`): golden pictures to the byte, and a comparison as an eye sees it, for the renderer on the GPU and for explaining a difference.
4. **An auditor** (`src/a11y_audit`): eight rules of WCAG 2.2 that a machine can decide.
5. **A random user** (`src/fuzz_replay`), who finds the shortest way to what is wrong, and a file format for failures.
6. **A runner** (`src/runner`) for suites, and the program `npktest-ui` for what a person does between two runs.

What it is not:

- **It doesn't test a window system.** Whether a compositor gets what it should is tested in `npkgui` and below it.
- **It is no certificate.** Whether a name says the right thing, whether the order makes sense, and much else of WCAG only a person can tell. Reports say so.
- **It doesn't test widgets of other repositories.** `npkterm` and `npkdocview` import it, and not the other way round.
- **It changes no golden picture by itself.** A person accepts it. Nothing that a program can connect to offers that.

## 2. What Surrounds It

### 2.1 What a harness needs of the toolkit

| Need | What `npkgui` has for it |
| :--- | :--- |
| Time as a value | `ui.now` is set by the host, and no widget reads a clock. Gates check that (`scripts/check_time_sources.sh`) |
| When the next frame is needed | `ui.wake_at`, and since this library `ui.wakes`: for each thing that waits or moves its key, when, and whether it ever ends (`UiWake`, `wake_for`) |
| Steps without a window system | The same functions that the hosts call: pointer, keys, text, touch, files, themes |
| What a screen reader knows | `access_tree`, which the bridge to AT-SPI reads, too |
| What the program wants of the desktop | `UiEvents` and its wishes: the clipboard, dialogs, other windows, the title |
| Threads | `has_next` and `do_next` of a `Program`: one thing at a time instead of threads that wait |
| Rules about what was painted | The scene knows for each command which thing it belongs to (`set_node`) |

### 2.2 What Nitpick gives, and what that means

- No closures and no reflection: a suite is a type with a list of names and a function that runs one of them, and a model for random use is a type, too.
- A trap ends the process. So each test has a process of its own.
- An allocation that fails is a trap. There is nothing to inject there.
- Strings in lists of structs are moved and not copied. Text that many things share is one list of bytes with places in it.

### 2.3 Faults of others, and what they mean here

| Known from others | What was done |
| :--- | :--- |
| Tests that sleep, and fail on a busy machine | There is no function to sleep with. Time is what a test lets pass |
| "Settled" that hangs on a bar that goes round for ever | What never ends says so (`always`). Anything else that isn't still in time is named |
| Golden pictures that an update of a driver changes | Only the processor's pictures are kept. The GPU's are compared with them while the test runs |
| A share of wrong pixels as the limit, in which a missing dot is lost | Squares of 8 x 8 pixels, and the mean of each tile |
| Shrinkers that leave a button down | What is taken out is always a whole deed |
| Shrinkers that end at another fault than they began with | The rule that is broken is the same, or the trace isn't taken. Others are noted |
| Test servers that listen on a network, and accept golden pictures by it | A socket in a folder, for the same user; what comes in by it is thrown away |
| Archives with `../` and links in them | The kernel goes the way (`openat2`) and refuses both |
| Names of widgets that become HTML in a report | Everything from the program is escaped, or stands in a block that no content can end |

## 3. Technical Specification

### 3.1 Time (`pump.npk`, `PORT-TUI-03`)

The clock is one number, microseconds since the window was opened. Frame `k` is at `k * 1,000,000 / refresh_hz`, a whole number made from the index, so that no error grows. `pump_us(dt)` goes to `now + dt` from one event to the next:

1. The earliest of these is next: a finger that has rested long enough, a step that the test has put off (`hand_later`), a frame that is due. A frame is due when the window has changed, when something in it waits for that moment, or when the caret blinks, and at the next moment for frames after that.
2. Steps of one moment come in the order in which they were said, and all of them before the frame of that moment.
3. A frame: the window is described again if something moves, then drawn, then looked at with the rules of section 3.10 that count for each frame.

`pump` goes to the next moment for a frame and draws one in any case. `settle_within` goes on until nothing is dirty, waits or moves but what never ends, and nothing is left for the program's threads; what still does after the time it was given is named with its name and how long it still waits (`ETuiSettleTimeout`). A time below 0, or past
`most_virtual_us`, is refused and moves nothing (`ETuiClockRange`). A window that wants to be described again each time it is described is a fault of the program (`ETuiTaskRunaway`).

Real clocks are read in `src/runner` only: for how long a test may take, and how long it took. `scripts/check_time_sources.sh FOLDER [ALLOWED]...` finds every source that reads one or sleeps, and is meant for other repositories, too.

### 3.2 Steps (`steps.npk`, `play.npk`)

Everything that happens to a window is a `UiStep`: a kind, a place in 64ths of a logical pixel, three numbers and a text. There are 30 kinds, whose numbers are in files and never change. Hands, scenarios and random use all make steps, and only `perform` does them, so that a trace that is played again goes the same way as the test that made it.

Steps of one deed have one number (`atom`): what happens from the moment a button, a key or a finger goes down until nothing is down any more, and a word of an input method from its first letter to its end. Time that passes is a step; so are frames that a test asked for, audits, and work that the program's threads have done.

### 3.3 The program's threads and its desktop (`work.npk`, `steps.npk`)

A `Program` of `npkgui` has threads for files, folders, pictures and whatever else it gives `workers` for. In a test none of them runs by itself. `let_work` does the first thing that waits, in a thread that lives as long as that takes, tells the program when all of it is there, and goes on with the next. A test can look at the window before.

What a program asks of the desktop is noted: `expect_asked` finds a dialog, a link, a new window or a notification, and `answer` is what the person chose. The clipboard is a list of bytes.

### 3.4 Finding (`find.npk`, `PORT-TUI-05`)

A `Locator` is a role, a name, a part of a name or value, a whole value, or a key; within another thing, and as the n-th of those that fit. It asks the tree that a screen reader is told of. When nothing fits, the failure lists what there is of that role; when more than one thing does, it lists them all (`ETuiNotFound`, `ETuiAmbiguous`).

### 3.5 Doing (`input.npk`, `PORT-TUI-06`)

A click goes to the middle of what can be seen of a thing, moved to a whole pixel of the screen, by a pointer that moves there first. What is covered, switched off or outside of what can be seen can't be clicked, and the failure says what lies over it (`ETuiCovered`). Keys go by their names, text by keys as from a keyboard that has every character, a key that is held
comes again after 500 ms and then every 33 ms, and input methods by what they are working on and what they have made.

### 3.6 Two pictures (`frame_diff.npk`, `PORT-TUI-07`)

All of it is arithmetic with whole numbers, so that it says the same on every machine and at every level of optimization.

1. **Tiles.** Rows are compared 32 bytes at a time. Tiles of 64 x 64 pixels that are the same aren't looked at again.
2. **Colours.** For each pixel the distance of Kotsarenko and Ramos in YIQ, as [pixelmatch 7.2.0](https://github.com/mapbox/pixelmatch/tree/v7.2.0) has it: the matrix in millionths, `0.5053 y² + 0.299 i² + 0.1957 q²`, from 0 to 35,215 (cyan next to red). The result is within 1 of the same in floating point.
3. **Smoothed edges.** A pixel that is too far off doesn't count when it is on an edge that is smoothed in another way: Vyšniauskas' test of 2009, in pixelmatch's form. It has darker and brighter neighbours, at most two that are as bright as itself, and the darkest or the brightest of them belongs to an area of one colour in both pictures. It is tried from each of them.
4. **Crowds.** The most wrong pixels in any square of 8 x 8.
5. **Tiles again**, those that have changed: the mean of Wang's SSIM of the brightness over squares of 8 x 8, and how far the mean brightness is off, in 64ths, which finds a shift of a whole area that no single pixel shows.

| Profile | Distance | In 8 x 8 | SSIM | Mean | For |
| :--- | ---: | ---: | ---: | ---: | :--- |
| `Exact` | every byte | 0 | | | golden pictures |
| `Tolerant` | 352 | 0 | 0.998 | 2 | golden pictures that a test marks with a reason, and for saying what is different |
| `CrossBackend` | 88 | 2 | 0.990 | 0.5 | the GPU next to the processor |

The numbers of `CrossBackend` come from six sheets of text, edges, shadows, icons and gradients (`tests/t_corpus.npk`). Right pictures of both renderers are at most 2 of 35,215 apart, with no wrong pixel, an SSIM of 0.999 and a mean of 0. Six defects are found in every sheet: a border one pixel off, a missing dot of 6 x 6, letters that cover an
eighth too much or too little, edges mixed in linear light, and a picture taken for linear. Three of the sheets are in `tests/corpus/diff`, so that this is tried where there is no lavapipe.

### 3.7 Golden pictures (`golden_store.npk`, `expect_picture.npk`, `PORT-TUI-08`)

`goldens/SUITE/TEST/NAME@SCALE-THEME.png`, and a line in `goldens/MANIFEST.tsv`: path, width, height, XXH64 of the pixels, XXH64 of the fonts, how it is compared, and why it isn't exact when it isn't. Names of suites and tests become names of files by `file_word`; two tests that would share one are refused before anything runs.

A test compares the sum of its pixels with the list. When that isn't the same it reads the picture, and writes what the window looks like now and both next to each other with the differences under `goldens/.pending/`; nothing else is touched. What is the same is pale and grey there, a smoothed edge yellow, and what is wrong crimson. `npktest-ui goldens accept` moves
pictures to their places and changes their lines. The same pixels always make the same file, so that nothing else changes in a commit. `npktest-ui goldens check` reads every picture and compares it with its line.

All files are reached from the store's folder by `openat2` with `RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS | RESOLVE_NO_MAGICLINKS`, and written under another name first (`confined.npk`).

### 3.8 Two renderers (`backends.npk`, `PORT-TUI-04`)

| Backend | What draws |
| :--- | :--- |
| `Processor` | `npkrender-fb`, into memory. No file is made in `/dev/shm` |
| `Lavapipe` | `npkrender-gpu` on Mesa's Vulkan driver for the processor, whose pictures are read back. No window system is asked for anything |
| `Both` | both, and each frame is compared with `CrossBackend`. The processor's is the one that golden pictures are compared with |

The driver runs in `npkvulkan`'s helper, a process of its own, with a manifest of its own (`VK_DRIVER_FILES`), no implicit layers and one thread. Where there is no manifest or no helper the test is skipped and says so. `inject_fault` kills that process, or stops it. Then the processor draws the same frame, and no step is lost. `StageConfig.patience` says how many times longer than in a program with a window the driver may take for an answer, 20 where nobody says anything else: on a machine that does ten other things a slow driver isn't a lost one. It doesn't change what a frame looks like, so it isn't part of a recording.

### 3.9 Fonts and everything else of the machine (`test_fonts.npk`)

A frame depends on the program, the steps and `StageConfig`, and on nothing else. The fonts are those of `npkgui` (`FontPolicy.BundledOnly`), and what a test adds from a folder with a `MANIFEST.tsv`, each only when its length and XXH64 are those of the list (`ETuiFontSetMismatch`). `assets/fonts` has parts of Amiri, Noto Serif Hebrew, Noto Sans CJK
KR and Noto Color Emoji, all under the OFL 1.1, which `tools/make_test_fonts.py` has made.

### 3.10 Rules (`PORT-TUI-09`, `PORT-TUI-10`)

| Rule | Criterion | When | What exactly |
| :--- | :--- | :---: | :--- |
| `name-role` | 4.1.2 (A) | frame | What can be used has a role, and a name that isn't blank. What has the focus can have it |
| `target-size` | 2.5.8 (AA), 2.5.5 (AAA) | frame | 24 x 24 pixels can be seen of it, or a circle of 24 around its middle meets no other target, nor the circle of another one that is too small. AAA: 44 x 44. Not for links in a text, nor for what the edge of a list cuts, nor for the bar above a window. What divides two panes is a warning |
| `contrast-text` | 1.4.3 (AA), 1.4.6 (AAA) | `settle`, `audit` | The window is drawn once more without its letters. Where both differ is ink. The lowest contrast that a hundredth of a text's ink has, and at least four pixels, is 4.5:1, or 3:1 from 24 pixels on or 18.67 in bold; AAA: 7:1 and 4.5:1 |
| `contrast-nontext` | 1.4.11 (AA) | `audit` | A border or a fill next to what is outside of it: 3:1 on some side. A warning |
| `keyboard` | 2.1.1, 2.1.2 (A) | `audit` | Tab comes to everything that can have the focus and back to where it began, and Shift+Tab goes the same way back. Lists, trees, tabs and the like are one stop. Where Tab writes, Escape leads out. A dialog keeps Tab inside, closes with Escape, and gives the focus back |
| `focus-visible` | 2.4.7 (AA) | `audit` | Some pixel in or around the thing is another one with the focus than without |
| `focus-not-obscured` | 2.4.11 (AA), 2.4.12 (AAA) | `audit` | Points four pixels apart: not all of them are covered or cut off; AAA: none |
| `focus-appearance` | 2.4.13 (AAA) | `audit` | As many pixels change by 3:1 as a line of two pixels around it has: `1000 n >= 4000 (w + h) - 3434 r`. A line of two pixels just inside of the edge counts as well |

Contrast is a quotient of whole numbers that is never rounded up, from a table of 256 values with 24 fractional bits that `tools/gen_srgb_q24_lut.py` makes. Every rule that is broken is said, and not only the first. `waive` makes an exception for a name; its reason is at least eight letters long and is in the report.

### 3.11 Random use, and shorter traces (`PORT-TUI-11`)

`fuzz` does deeds that are picked from what is in the window: clicks, drags, wheels, touch, keys, chords, texts in several scripts, input methods, the clipboard, other sizes, scales and themes, the focus that goes and comes, and time that passes. The numbers are those of xoshiro256** from one seed. After each deed the program's `Model` may say in `check` that
something isn't as it should be; the rules count anyway.

When something is wrong:

1. The trace is played twice more with the program as new. Unless it fails for the same reason both times it is called flaky, and stays as it is.
2. Half of the deeds are taken out, then a quarter, and so on down to single ones, and those again until each one that is left is needed.
3. What is left gets simpler: fewer moves, shorter texts, a single frame instead of a longer time, the middle of a thing instead of some place in it.

Each step that is kept makes the trace shorter, so that this ends; `most_shrink_replays` ends it earlier, and the report says so then. The reason is the rule that is broken. Another one that is met on the way is noted and not followed.

### 3.12 `.npkreplay` (`replay_format.npk`, `replay_file.npk`, `PORT-TUI-12`)

Little-endian. 32 bytes come first: `NPKRPLY` and a 0, the version of the format (16 bits, now 1), that of the steps (16 bits, now 1), flags (32 bits; 1: the oldest pictures were left out), the number of sections (32 bits), 32 bits of zero, and XXH64 of these 24 bytes. Each section has 32 bytes before it: four letters, flags (32 bits; 1: an LZ4 frame), its
length here and plain (64 bits each), and XXH64 of the plain bytes. Zeros fill it up to a multiple of 8.

| Section | Content |
| :--- | :--- |
| `CONF` | Lines `name value`: what `StageConfig` says, and the sum of the fonts |
| `EVNT` | The steps in numbers of seven bits in each byte: kind, length of the rest, microseconds since the step before, its deed counted from the one before, `x`, `y`, `a`, `b`, `c`, and the text |
| `HASH` | 24 bytes for each frame: microseconds, steps before it, XXH64 of its pixels |
| `FAIL` | The rule, the step, and what was said |
| `ACCS` | What a screen reader is told of the window, a line for each thing |
| `REPR` | The steps as a scenario, with a remark before each deed |
| `FRAM` | Pictures as QOI: number (0 is the golden picture), length, bytes. The last ones, or all of them with `--record-frames` |

Everything is looked at before memory is taken for it: 1 GiB for a file, 256 MiB for a section, a million steps, 1 MiB for a text, 8,192 x 8,192 pixels. Sections that nobody knows are left alone. A newer version is refused (`ETuiReplayVersion`), and `tests/assets/version1.npkreplay` has to be readable for ever. A file that has more than `most_bundle_bytes` of pictures loses the oldest.

`replay` does the steps again and compares each frame's sum: another picture is `ETuiReplayDiverged`, with the first frame that differs, and so not taken for the failure itself.

### 3.13 Reports, and who looks on (`report.npk`, `watch.npk`)

For a test that fails `test-results/` has `SUITE.TEST.md`, `.png` and `.npkreplay`. In the Markdown everything that comes from the program is escaped or in a block with four spaces before each line, and control characters are gone.

`--here --watch=SOCKET` runs all tests in one process and shows each frame to up to eight viewers of the same user, who is asked of the kernel (`SO_PEERCRED`); the file has the rights 0600 from its first moment. Messages are four letters, 32 bits of zero, a length of 64 bits, and the bytes: `TEST`, `FRAM` with a picture as QOI, `SAID`. Nobody is listened to, and
who doesn't take a picture within a second isn't waited for again.

### 3.14 Suites (`suite.npk`, `runner.npk`, `npktest_ui_cli.npk`)

A `Suite` has a name, names of tests, and a function that runs one. `run_suite` reads the command line and starts this program once more for each test, as many at a time as there are processors. The last thing that such a process writes is a mark and the outcome; one that ends without it has crashed, and one that takes longer than `--timeout-ms` (60,000) is
killed. A runner that is killed takes its tests with it. Results are told in the order of the suite. With `--deterministic-report` no time is in them, and they are the same to the byte for any number of jobs.

A part of a suite (`--shard=I/N`) has the tests whose XXH64 leaves `I` when it is divided by `N`, so that it stays the same when tests are added. Exit codes: 0 all is well, 1 something has failed, 2 the command line is wrong, 3 something was skipped although `--no-skips` was given. `--update-goldens` is refused where `CI` is set.

### 3.15 What is different from the plan

| Planned | Built | Why |
| :--- | :--- | :--- |
| Workers that run many tests each, and are started again after a crash | A process for each test | Nothing that a test leaves behind reaches the next one, and starting costs a few milliseconds |
| `REPR` as the source of a Nitpick test | A scenario | It can be read, changed and run without building anything |
| `EVNT` with fixed fields, `CONF` as a struct | Numbers of variable length, lines of text | A third of the size, and a new value needs no new version |
| `ddmin` with chunks that grow and shrink | Halves, quarters, and so on | The same result in the tests, and easier to see that it ends |
| `AccessSink` that records what changes | `access_tree`, asked when something is looked for | Nothing has to be kept in step |
| `TimerId` and an order of timers | Things in the window that wait, by their keys | The toolkit has no timers besides |
| A limit for tasks that go on for ever | A limit for a window that wants to be described again and again | There are no tasks; a program's threads have their turn when the test says so |
| Budget in seconds for shrinking | In tries only | It must not depend on the machine |
| 24 x 24 for what divides two panes | A warning | Every desktop has thin ones, there is no room around them, and the keyboard moves them, too |
| `CrossBackend` with a distance of 352 and a mean of 2 | 88 and 0.5 | Measured: both renderers are nearer to each other than was thought |
| `Frame` rules for the trees of AT-SPI, with states as bits | The toolkit's own tree | The bridge makes AT-SPI's states from it, and `npkgui` tests that |
| OKLab and HyAB as another distance | Not built | No test needs it |
| Clock reads in the command line | In `src/runner` | That is where tests are ended |
| `run_headless_selftest_ci.sh` | `tests/tui02_house.py` | It is a test like the others |
| Loss of a peer on the bus as a fault | In `npkgui`'s tests | No test here has a bus |
| Comparing 1080p with 5 % changed in less than 2 ms, 0.25 ms for the tiles that are the same | See [MILESTONES.md](../roadmap/MILESTONES.md) | 0.25 ms is less than memory needs to be read on the machine it was measured on |

## 4. Repository Layout & 12-Port Contract (`PORT-TUI-01..12`)

```
npktest-ui/
├── LICENSE
├── README.md
├── nitpick.toml
├── examples/
│   └── counter_test.npk
├── research/
│   └── NPKTEST-UI-MASTER-BLUEPRINT.md
├── roadmap/
│   ├── MILESTONES.md
│   └── PHASE0-CHECKLIST.md
├── scripts/
│   ├── build.sh
│   ├── check_time_sources.sh
│   ├── ci.sh
│   ├── nikos_gate.py
│   ├── verify_nikos.sh
│   └── verify_seed.sh
├── src/
│   ├── a11y_audit/
│   │   ├── audit.npk
│   │   ├── contrast.npk
│   │   ├── frame_rules.npk
│   │   ├── srgb_q24_lut.npk
│   │   ├── targets.npk
│   │   └── text_contrast.npk
│   ├── api/
│   │   └── npktest_ui_api.npk
│   ├── bin/
│   │   └── npktest_ui_cli.npk
│   ├── contracts/
│   │   ├── test_errors.npk
│   │   └── test_types.npk
│   ├── fuzz_replay/
│   │   ├── deeds.npk
│   │   ├── faults.npk
│   │   ├── fuzz.npk
│   │   ├── kept_frames.npk
│   │   ├── random.npk
│   │   ├── remarks.npk
│   │   ├── replay.npk
│   │   ├── replay_file.npk
│   │   ├── replay_format.npk
│   │   ├── report.npk
│   │   ├── shrink.npk
│   │   ├── step_words.npk
│   │   ├── watch.npk
│   │   └── watch_client.npk
│   ├── harness/
│   │   ├── backends.npk
│   │   ├── play.npk
│   │   ├── pump.npk
│   │   ├── steps.npk
│   │   ├── test_fonts.npk
│   │   ├── tester.npk
│   │   └── work.npk
│   ├── locators/
│   │   ├── find.npk
│   │   ├── input.npk
│   │   └── scenario.npk
│   ├── perceptual/
│   │   ├── expect_picture.npk
│   │   ├── frame_diff.npk
│   │   ├── golden_store.npk
│   │   └── heat_picture.npk
│   ├── runner/
│   │   ├── options.npk
│   │   ├── runner.npk
│   │   ├── suite.npk
│   │   └── summary.npk
│   ├── seed/
│   │   └── npktest_ui_seed.npk
│   └── store/
│       ├── confined.npk
│       ├── picture_files.npk
│       └── words.npk
└── tools/
    ├── gen_srgb_q24_lut.py
    └── make_test_fonts.py
```

Everything that a test uses is in `src/api/npktest_ui_api.npk`. The names of the plan are in brackets where they were others.

| Port | Modules | What it offers | Who uses it |
| :--- | :--- | :--- | :--- |
| **`PORT-TUI-01`** | `src/contracts/test_types.npk`, `src/contracts/test_errors.npk` | `StageConfig` (`HarnessConfig`), `stage_config`, `Backend` (`BackendMode`), `Profile` (`ComparisonProfile`), `Tolerance`, `WcagLevel`, `UiStep`, `Trace`, `FrameMark`, `ETuiExpected`, `ETuiNotFound`, `ETuiSkipped` | every suite; `npkterm`, `npkdocview`, `npkforge` |
| **`PORT-TUI-02`** | `src/harness/tester.npk`, `src/perceptual/frame_diff.npk` | `Tester` (`UiHarness`), `Stage`, `new_stage`, `on_stage`, `blame`, `warn`, `say`, `waive`, `DiffVerdict` | all modules, every suite |
| **`PORT-TUI-03`** | `src/harness/pump.npk`, `src/harness/steps.npk`, `src/harness/play.npk`, `src/harness/work.npk`, `src/harness/tester.npk` | `clock_now_us`, `begin`, `pump`, `pump_us`, `settle_within` (`pump_and_settle_bounded`), `is_settled`, `hand_later`, `show_window`, `play`, `let_work` | every suite |
| **`PORT-TUI-04`** | `src/harness/backends.npk`, `src/harness/test_fonts.npk` | `draw_window` (`HeadlessFbHost`, `HeadlessLavapipeVkHost`), `find_lavapipe`, `find_driver`, `end_drawing`, `add_fonts` (`PinnedFontSet`), `fonts_hash` | `PORT-TUI-03`, `PORT-TUI-08` |
| **`PORT-TUI-05`** | `src/locators/find.npk` | `Locator`, `by_role` (`by_role_name`), `by_name` (`by_label`), `by_text`, `by_value`, `by_key` (`by_anvil_id`), `the_only`, `the_nth`, `inside`, `expect`, `expect_there`, `expect_seen` (`expect_visible`), `expect_gone`, `expect_value`, `expect_usable`, `expect_focused`, `expect_asked` | every suite, `PORT-TUI-06` |
| **`PORT-TUI-06`** | `src/locators/input.npk`, `src/locators/scenario.npk` | `click`, `tap`, `hover`, `drag_by` (`drag_paired`), `drag_onto`, `wheel_over`, `type_in` (`type_utf8`), `press` (`send_chord`), `hold_key`, `hold_mods`, `compose` (`ime_preedit`), `commit`, `set_scale` (`set_dpi_scale`), `resize`, `do_deed`, `answer`, `run_scenario` | every suite, `PORT-TUI-11` |
| **`PORT-TUI-07`** | `src/perceptual/frame_diff.npk` | `yiq_perceptual_delta_scaled`, `is_vysniauskas_aa_pixel`, `diff_frames` (`diff_frames_tiled`), `diff_marked`, `tolerance_of` | `PORT-TUI-04`, `PORT-TUI-08`, `npkforge` |
| **`PORT-TUI-08`** | `src/perceptual/expect_picture.npk`, `src/perceptual/golden_store.npk`, `src/perceptual/heat_picture.npk`, `src/store/confined.npk` | `expect_picture` (`expect_golden_match`), `expect_picture_near`, `Manifest` (`GoldenManifest`), `accept_goldens` (`golden_accept_pending`), `orphans`, `compare_all` (`write_diff_heatmap_png`), `read_inside`, `write_inside` | every suite, the program `npktest-ui` |
| **`PORT-TUI-09`** | `src/a11y_audit/contrast.npk`, `src/a11y_audit/targets.npk`, `src/a11y_audit/text_contrast.npk` | `ratio_of` (`audit_contrast_srgb`), `needed_for`, `keeps_distance` (`wcag22_sc258_target_ok`), `is_large_enough`, `is_ring_enough` (`audit_focus_sc2411_sc2413`), `is_flush_ring`, `look_at_text`, `look_at_shapes` | `PORT-TUI-10` |
| **`PORT-TUI-10`** | `src/a11y_audit/audit.npk`, `src/a11y_audit/frame_rules.npk` | `audit` (`audit_atspi_cache_snapshot`, `prove_tab_ring_finite`), `settle`, `look_at_rules` (`atspi_node_invariants_ok`) | every suite, `npkforge` |
| **`PORT-TUI-11`** | `src/fuzz_replay/shrink.npk`, `src/fuzz_replay/fuzz.npk`, `src/fuzz_replay/faults.npk`, `src/fuzz_replay/random.npk` | `Model` (`trait:UiModel`), `fuzz` (`fuzz_and_shrink_ui`), `shrink`, `inject_fault` (`inject_driver_fault`), `hurt_process`, `random` | every suite |
| **`PORT-TUI-12`** | `src/fuzz_replay/replay_format.npk`, `src/fuzz_replay/replay_file.npk`, `src/fuzz_replay/replay.npk`, `src/fuzz_replay/report.npk`, `src/runner/runner.npk`, `src/runner/suite.npk` | `read_replay` (`open_npkreplay_bundle`), `replay_bytes` (`write_npkreplay_bundle`), `replay` (`replay_bundle`), `replay_model`, `report_bytes` (`emit_escaped_report`), `write_failure`, `Suite` (`TestEntry`), `run_suite` (`tui_main`) | every suite, `npkforge`, the bridge of `PORT-F4I-03` |

From the bottom: `frame_diff`, `contrast`, `targets`, `random` and `words` know no other library, and `picture_files` only `npkimg`. Nothing here knows `npkvideo`, `npkdocview`, `npkterm`, `npkaudio` or `npkbus`.

## 5. Work Packages (`WP-TUI-01..28`)

Every file belongs to one of them; `tests/check_npktest_ui_plan.py` compares this table with the repository. `assets/fonts`, `goldens` and `tests/corpus/diff` belong to their packages as folders.

| WP | Title | Files | Gates |
| :--- | :--- | :--- | :--- |
| **`WP-TUI-01`** | Types, errors, building, fonts for tests | `nitpick.toml`, `.gitignore`, `scripts/build.sh`, `scripts/verify_seed.sh`, `src/seed/npktest_ui_seed.npk`, `src/contracts/test_types.npk`, `src/contracts/test_errors.npk`, `src/api/npktest_ui_api.npk`, `assets/fonts/`, `tools/make_test_fonts.py` | `AT-TUI-01` |
| **`WP-TUI-02`** | The clock | `src/harness/pump.npk`, `scripts/check_time_sources.sh`, `tests/t_clock.npk` | `AT-TUI-02`, `AT-TUI-23` |
| **`WP-TUI-03`** | The window under test | `src/harness/tester.npk`, `src/harness/steps.npk`, `src/harness/test_fonts.npk`, `tests/assets/wrong-fonts/` | `AT-TUI-03`, `AT-TUI-05` |
| **`WP-TUI-04`** | Drawing without a screen | `src/harness/backends.npk` | `AT-TUI-04` |
| **`WP-TUI-05`** | Both renderers | `tests/t_drawing.npk`, `tests/t_corpus.npk` | `AT-TUI-04`, `AT-TUI-11` |
| **`WP-TUI-06`** | Finding things | `src/locators/find.npk` | `AT-TUI-06` |
| **`WP-TUI-07`** | The pointer, wheels and touch | `src/locators/input.npk` | `AT-TUI-07` |
| **`WP-TUI-08`** | Keys, input methods, the clipboard, dialogs, and work in the background | `src/harness/work.npk`, `tests/t_input.npk` | `AT-TUI-07`, `AT-TUI-08` |
| **`WP-TUI-09`** | Scenarios | `src/locators/scenario.npk`, `src/fuzz_replay/step_words.npk` | `AT-TUI-06`, `AT-TUI-19` |
| **`WP-TUI-10`** | Tiles that are the same | `tests/batch.npk` | `AT-TUI-09` |
| **`WP-TUI-11`** | Colours as an eye tells them apart | `src/perceptual/frame_diff.npk`, `tests/numbers.npk` | `AT-TUI-10` |
| **`WP-TUI-12`** | Smoothed edges | `tests/tui13_pictures.py`, `tests/pixelmatch_marks.mjs`, `tests/assets.py`, `tests/assets.lock` | `AT-TUI-11` |
| **`WP-TUI-13`** | Crowds, tiles, and the limits | `tests/tui11_corpus.py`, `tests/corpus/diff/` | `AT-TUI-10`, `AT-TUI-11` |
| **`WP-TUI-14`** | Golden pictures | `src/perceptual/{golden_store,heat_picture,expect_picture}.npk`, `src/store/{confined,picture_files,words}.npk`, `goldens/` | `AT-TUI-12`, `AT-TUI-19`, `AT-TUI-25` |
| **`WP-TUI-15`** | Contrast | `src/a11y_audit/{contrast,srgb_q24_lut,text_contrast}.npk`, `tools/gen_srgb_q24_lut.py` | `AT-TUI-13` |
| **`WP-TUI-16`** | Targets | `src/a11y_audit/targets.npk`, `tests/tui16_rules.py` | `AT-TUI-14` |
| **`WP-TUI-17`** | What one sees of the focus | `tests/t_rules.npk` | `AT-TUI-15` |
| **`WP-TUI-18`** | Names and roles in each frame | `src/a11y_audit/frame_rules.npk` | `AT-TUI-16` |
| **`WP-TUI-19`** | The round with Tab | `src/a11y_audit/audit.npk`, `tests/t_gallery.npk` | `AT-TUI-16` |
| **`WP-TUI-20`** | Random use | `src/fuzz_replay/{random,deeds,fuzz}.npk` | `AT-TUI-17` |
| **`WP-TUI-21`** | Shorter traces | `src/fuzz_replay/{shrink,remarks}.npk`, `src/harness/play.npk` | `AT-TUI-17` |
| **`WP-TUI-22`** | Drivers that die | `src/fuzz_replay/faults.npk` | `AT-TUI-18` |
| **`WP-TUI-23`** | `.npkreplay` | `src/fuzz_replay/{replay_format,replay_file,replay,kept_frames}.npk`, `tests/t_traces.npk`, `tests/assets/version1.npkreplay` | `AT-TUI-18`, `AT-TUI-20`, `AT-TUI-24` |
| **`WP-TUI-24`** | Reports, and who looks on | `src/fuzz_replay/{report,watch,watch_client}.npk`, `tests/tui24_files.py` | `AT-TUI-19` |
| **`WP-TUI-25`** | The runner, and the program `npktest-ui` | `src/runner/{options,runner,suite,summary}.npk`, `src/bin/npktest_ui_cli.npk`, `tests/t_trouble.npk`, `tests/tui25_runner.py` | `AT-TUI-20`, `AT-TUI-22`, `AT-TUI-25` |
| **`WP-TUI-26`** | Proofs | `scripts/{verify_nikos.sh,nikos_gate.py}`, `tests/tui21_proofs.{npk,py}`, `tests/veil.npk`, `tests/nikos_gate.py`, `tests/nikos_unproven.json` | `AT-TUI-21` |
| **`WP-TUI-27`** | The suite of this library | `tests/{house,room,told}.npk`, `tests/{tui02_house,house_env,suite}.py`, `tests/npkc_prepared.py` | `AT-TUI-03`, `AT-TUI-05`, `AT-TUI-22` |
| **`WP-TUI-28`** | Documents and CI | `README.md`, `roadmap/MILESTONES.md`, `examples/counter_test.npk`, `scripts/ci.sh`, `.github/workflows/ci.yml`, `.github/ci/{get-siblings.sh,setup-tools.sh,pins.env,requirements.txt}`, `tests/tui28_readme.py`, `tests/check_npktest_ui_plan.py` | `AT-TUI-22` |

## 6. Acceptance Gates (`AT-TUI-01..25`)

What was measured is in [MILESTONES.md](../roadmap/MILESTONES.md).

1. **`AT-TUI-01`** Everything compiles with `--extra-picky=no-wildx`; no C library is linked; nothing works with floating point; raw pointers are only where a window keeps the address of its tester and where rows are compared. No source knows `npkvideo`, `npkdocview`, `npkterm` or `npkaudio`.
2. **`AT-TUI-02`** A thousand frames with a caret that blinks, a bar that goes round and a box that moves have the same times and pixels a hundred times over. `settle` ends although they never do, and names something else that doesn't.
3. **`AT-TUI-03`** Every picture is the same without `/etc/fonts`, `/usr/share/fonts`, `HOME`, a display and a network. A font that isn't the one of the list is refused before anything is drawn.
4. **`AT-TUI-04`** `npkrender-gpu` draws on lavapipe without any window system, and each frame passes `CrossBackend` next to the processor's. Without lavapipe or the helper the tests say that they are skipped.
5. **`AT-TUI-05`** Both renderers draw 3840 x 2160 where `/dev/shm` has 64 MiB, and nothing is left there.
6. **`AT-TUI-06`** One of 5,000 things in a window is found in less than 2 ms on any machine, and how long it takes is measured; when two have the same role and name both are listed.
7. **`AT-TUI-07`** Clicks, drags and wheels come to the same things at 100, 125, 150 and 200 %.
8. **`AT-TUI-08`** Words of an input method that are changed, taken and given up, chords, keys that are held and a text that is pasted leave the text, the caret and the selection that they should.
9. **`AT-TUI-09`** Two pictures of 1920 x 1080 with 5 % of their tiles changed: only those tiles are looked at pixel by pixel. How long that takes is measured.
10. **`AT-TUI-10`** The distance of two colours is within 1 of floating point, for all corners of the cube and 400,000 random pairs.
11. **`AT-TUI-11`** Each pixel is marked as pixelmatch 7.2.0 marks it. Right pictures of both renderers are the same by `CrossBackend` with half of every limit, and each of six defects isn't.
12. **`AT-TUI-12`** A picture that isn't the golden one is written next to it, with what is different in yellow and crimson.
13. **`AT-TUI-13`** The contrast of 65,536 pairs of greys and 300,000 of colours is on the same side of 3, 4.5 and 7 as in floating point.
14. **`AT-TUI-14`** Targets of 20 x 20 with 4 pixels between them pass, and without them they don't; one that is a pixel away from a wide neighbour doesn't. 100,000 random pairs are judged as in floating point.
15. **`AT-TUI-15`** A focus that can't be seen, one under a bar, one half under it for AAA, and a ring that is too thin are found; a ring of two pixels at the edge isn't.
16. **`AT-TUI-16`** A button without a name, a focus where it can't be, Tab that is caught, a thing that Tab doesn't come to, and a dialog that Escape doesn't close are found. An exception without a reason is refused. Every page of `npkgui`'s gallery keeps all rules in three themes.
17. **`AT-TUI-17`** A trace of 250 deeds becomes one of five at most, with every button up again. None and one deed stay what they are, one that fails two times in three is called flaky, another fault is noted and not followed, and ten tries are too few and it is said.
18. **`AT-TUI-18`** The driver is killed and stopped before and after each frame of a drag, and at random moments: every picture is the one that the processor draws, and the drag ends where it should.
19. **`AT-TUI-19`** Names with `..` and links in any part lead nowhere, the socket for viewers is 0600 and no port of a network is open, and names like `<script>` are only text in a report.
20. **`AT-TUI-20`** Each failure can be played again to the same frame. One of version 1 stays readable. Where the program draws something else now, the first such frame is named.
21. **`AT-TUI-21`** NIKOS finds the harnesses for pictures, contrast, targets, names, patterns, numbers of files and random numbers `SAFE`, and the seed.
22. **`AT-TUI-22`** The suite of this library passes at `-O2`, and at `-O0` in a room without fonts, home, display and network; what is told and written is the same to the byte, and so it is for one job and for eight.
23. **`AT-TUI-23`** No source but those of the runner reads a clock. Steps of one moment come in their order and before its frame, a time below 0 or past the end moves nothing, a window that never rests is named, and an hour with a blinking caret has only the frames in which it changes.
24. **`AT-TUI-24`** 100,000 damaged `.npkreplay` files, and a small one cut off at each byte, are read or refused. Lengths that are too large, sums that are wrong, and newer versions are each refused with their own words, and what nobody knows is left alone.
25. **`AT-TUI-25`** Golden pictures change only when somebody accepts them: a run writes under `.pending/` alone, and `--update-goldens` does nothing where `CI` is set. What no test asks for is named. A test that crashes and one that never ends are called that, and the others run. All shards together run each test once.

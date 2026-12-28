Model: Neon
Date: 2026-12-27
Project: `npktest-ui` (Linux-Native Compositor-Free UI Test Harness, `FakeAsync` Virtual-Clock Driver, Tile-Hashed YIQ/OKLab + Vyšniauskas Anti-Aliasing Golden Differ, WCAG 2.2 / AT-SPI2 Auditor & Stateful `QOI+LZ4` Trace Shrinker in Nitpick)
Target Repository: `https://github.com/shaglama/npktest-ui` (initial commit `8aabfed741bb6eaa07a17d0a8b3d48b8b918e503`, `Apache-2.0`)
Platform Scope: **100% Linux-Focused** (Zero Windows UIA or macOS NSAccessibility shims; compositor-free `npkrender-fb` + Mesa `lavapipe` offscreen `VkImage` readback + AT-SPI2 node rules on the toolkit's access tree, with no bus connection)
Companion Repositories: `npkgui` (`80aed38`), `npkrender-scene` (`c3dab1e`), `npkrender-fb` (`c6fadab`), `npkrender-gpu` and `npkvulkan` (`8c9b515`) (both through `npkrender-scene`), `npkbus` (`b0e6b5c`), `npkimg` (`91ed846`), `npkcompress` (`e934f11`). Consumers, not dependencies (section 2.3): `npkterm` (`35ef4e3`), `npkvideo` (`bcd6a8d`), `npkdocview` (`44b2d8c`), `npkforge` (`9c67a7e`)
Mandate: `safety > correctness > performance > all else` (`100% --extra-picky=no-wildx`, zero `sleep()` flakiness, zero host `fontconfig` drift, zero `/dev/shm` `64 MiB` Docker `SIGBUS` traps, WCAG 2.2 AA/AAA + AT-SPI2 per-frame assertions, Z3/`npkprove` + NIKOS `SAFE`)

# `npktest-ui` Master Architecture & Parallel Implementation Blueprint

## 1. Executive Mandate & Compositor-Free Linux UI Verification Architecture

**`shaglama/npktest-ui`** (`NPKTest-UI -- UI Test Library for Nitpick`, initial commit `8aabfed741bb6eaa07a17d0a8b3d48b8b918e503`) is Nitpick's **100% Linux-native, zero-C, deterministic UI automation, perceptual visual-regression, WCAG 2.2 / AT-SPI2 accessibility verification, and stateful property-based UI fuzzing library**. It is the harness with which `npkgui`, `npkterm`, `npkdocview`, `npkvideo` and the 4-pane `npkforge` workbench test their widgets, each in its own repository (section 2.3), in unprivileged headless Linux containers: without Xvfb, without Wayland compositor races, and without a single `sleep()` call.

Traditional GUI test suites fail in production CI for four recurring practitioner reasons:
1. **Wall-Clock & Animation Flakiness**: Real timers cause cursor blinks, spring easings, `npkterm` `DECSET 2026` watchdogs, and A/V frame pacing to race against CPU load, while `pumpAndSettle()` deadlocks on perpetual spinners ([Flutter WidgetTester Blog](https://flutter.dev/blog/event-loop-in-widget-tester), [DCM 2025-07-30](https://dcm.dev/blog/2025/07/30/navigating-hard-parts-testing-flutter-developers/)).
2. **Container Environment Traps (`fontconfig`, Mesa WSI & `/dev/shm` `SIGBUS`)**: Unpinned `/etc/fonts` shifts glyph metrics by 1 px across distros ([recipes #21](https://github.com/thedavidmeister/recipes/issues/21)); Mesa `26.2.6` / `26.3.0` (`Oct–Nov 2026`) dropped `VK_EXT_headless_surface` on `lavapipe` builds without WSI ([Mesa 26.3.0 Relnotes](https://docs.mesa3d.org/relnotes/26.3.0.html); release numbers and claim unverified, and nothing here depends on them because no surface extension is used); and triple-buffering `3840x2160` RGBA8 (`31.64 MiB`/frame) in `/dev/shm` blows past Docker's `64 MiB` default `tmpfs`, killing runners with `SIGBUS` (exit `135`, [DevOps Drop 2026-12-08](https://devopsdrops.uk/encyclopedia/sigbus)).
3. **Brittle Pixel Diffs vs Over-Permissive Thresholds**: Exact SHA-256 frame hashes break on 1-LSB edge anti-aliasing differences between `npkrender-gpu` Slug GPU curves and `npkrender-fb` `4xN` SIMD strips, whereas raising `max_failed_pixels > 10` silently masks shifted 1px borders or missing icons ([egui_kittest Docs](https://docs.rs/egui_kittest)).
4. **Dev-Server CVEs**: Recent UI test runners suffered RCE/file-write vulnerabilities through their dev servers: Storybook leaked its WebSocket auth token to LAN clients, which could then write story files (**`CVE-2026-114126`**, CVSS 8.7), and accepted events from a malicious website embedding the preview (**`CVE-2026-114125`**, CVSS 8.6, Oct 2026, [SentinelOne](https://www.sentinelone.com/vulnerability-database/cve-2026-114126/)).

`npktest-ui` solves all four by construction across **Five Pure-Nitpick Subsystems**:
- **Subsystem 1 — Compositor-Free Dual-Backend Harness & `FakeAsync` Microsecond Clock (`src/harness/*`)**: Steps a pure virtual microsecond clock (`virtual_clock_advance_us`) across both `npkrender-fb` (anonymous heap tiles, `0` `/dev/shm` footprint!) and Mesa `lavapipe` (`VK_ICD_FILENAMES` + `VK_DRIVER_FILES` pinned, pure offscreen `VkImage` + linear staging buffer readback requiring **zero** `VK_EXT_headless_surface` or X11/Wayland sockets!), using only the bundled font set of section 2.6 (`0` host `fontconfig` queries). The clock contract is section 2.4.
- **Subsystem 2 — Semantic AT-SPI2 Locators & HiDPI Input Injector (`src/locators/*`)**: Queries the access-tree snapshot that a recording `AccessSink` (`PORT-TK-15`) keeps in process, expressed in AT-SPI2 roles and states (`get_by_role_name`, `get_by_label`, or deterministic `AnvilId` escape hatch per `egui_kittest` / `nornir-robotui`), and synthesizes multi-button pointer, kinetic wheel, touch, IME preedit, and XKB key chords across `1.0x`, `1.25x`, `1.5x`, and `2.0x` HiDPI scales.
- **Subsystem 3 — `< 2 ms` `64x64` Tile-Hashed Perceptual & Anti-Aliasing-Aware Golden Differ (`src/perceptual/*`)**: Combines `u64` SIMD tile equality fast-paths with integer-scaled **Kotsarenko & Ramos (2010) YIQ** (`yiq_perceptual_delta_scaled`, max delta `35,215`, the [mapbox/pixelmatch](https://github.com/mapbox/pixelmatch/tree/v7.2.0) metric through `7.2.0`) (**OKLab/HyAB**, the [pixelmatch](https://github.com/mapbox/pixelmatch) `8.0` metric, is deferred), **Vytautas Vyšniauskas (2009)** `3x3` anti-aliased slope detection ([Vyšniauskas 2009](https://www.researchgate.net/publication/234126755_Anti-aliased_Pixel_and_Intensity_Slope_Detector)), `N x N` `windowSize` spatial clustering, and 8-bit **Wang SSIM** (`C1 = 6.5025`, `C2 = 58.5225`).
- **Subsystem 4 — Per-Frame WCAG 2.2 AA/AAA & Linux AT-SPI2 Conformance Auditor (`src/a11y_audit/*`)**: Checks, on every frame or at audit points as section 2.2 item 5 assigns each rule, May-2021 W3C `0.04045` sRGB contrast (`4.5:1` / `3.0:1`), **WCAG 2.2 SC 2.5.8 Target Size (`24x24` px + circle spacing exception)**, **SC 2.4.11 Focus Not Obscured (AA)**, **SC 2.4.13 Focus Appearance (AAA `2px` perimeter + `3:1` delta)**, AT-SPI2 state bitset validity, and modal-aware finite `Tab`-ring cycles!
- **Subsystem 5 — Stateful Property-Based UI Fuzzer, Paired-Event Shrinker & `.npkreplay` Recorder (`src/fuzz_replay/*`)**: Lockstep `ReferenceStateMachine` injecting chaotic inputs + mid-frame `EDriverFault` GPU-helper kills, shrinking failing traces while preserving `MouseDown`/`MouseUp` pairing (the zero-length-range underflow reported as `proptest #671`, unverified id, cannot occur: section 2.8), and writing workspace-confined `.npkreplay` bundles (event trace, frame hashes, optional `QOI+LZ4` frames, a shrunk Nitpick reproducer test and an escaped Markdown report: section 2.7).

## 2. Verified Mathematical & Protocol Specifications

### 2.1 Integer Perceptual Color Delta, Vyšniauskas (2009) AA Detector & Tile Fast-Path

| Stage | Exact Mathematical Contract (`0` Floating-Point Drift Across `-O0`/`-O2` or x86_64/ARM64) | Reference |
| :--- | :--- | :--- |
| **Stage 1: `64x64` Tile SIMD Cull** | Partition frame into `64x64` (`16 KiB`) RGBA8 tiles (`1920x1080` = `510` tiles; `3840x2160` = `2,040` tiles). Compare `u64x4` words first; identical tiles skip Stages 2–4 (timing: `AT-TUI-09`). | `npkrender-fb` dirty-tile grid alignment |
| **Stage 2: YIQ Perceptual Delta²** | For `(dr, dg, db) = (r1-r2, g1-g2, b1-b2)`: `y = 0.29889531*dr + 0.58662247*dg + 0.11448223*db`, `i = 0.59597799*dr - 0.27417610*dg - 0.32180189*db`, `q = 0.21147017*dr - 0.52261711*dg + 0.31114694*db`; `delta = 0.5053*y² + 0.299*i² + 0.1957*q²` (max sRGB corner Cyan vs Red = `35,214.75`; default `threshold = 0.1` -> `35215 * 0.1² = 352.15`). The integer form scales the matrix by `10^6` and rounds the final division, which stays within `0.6` of the float64 value; a three-digit matrix (`0.299`, `0.587`, ...) is off by up to `86` on saturated pairs. The **OKLab + HyAB** mode is deferred (section 2.5). | [Kotsarenko & Ramos 2010](http://riaa.uaem.mx/xmlui/bitstream/handle/20.500.12055/91/progmat222010Measuring.pdf?sequence=1), [pixelmatch 7.2.0](https://github.com/mapbox/pixelmatch/tree/v7.2.0) |
| **Stage 3: Vyšniauskas `3x3` AA Filter** | Inspects `8` neighbors around `(x, y)`: counts `zeroes` (neighbors of equal brightness `Y`, starting at `1` when `(x, y)` is on the image border), negative luminance slopes, and positive slopes. If `zeroes > 2` or monotonic (no sign change), **not AA**! Otherwise verifies darkest `(minX, minY)` or brightest `(maxX, maxY)` neighbor has `>= 3` identical-color siblings (`hasManySiblings`, same border rule) in *both* reference and actual frames. The test runs once centered on the reference frame and once on the actual frame; either hit excludes the pixel—separating smooth Slug/`4xN` glyph edges from 1px shifted borders! | [Vyšniauskas 2009](https://www.researchgate.net/publication/234126755_Anti-aliased_Pixel_and_Intensity_Slope_Detector) |
| **Stage 4: `N x N` Window & SSIM Gate** | Fails immediately if non-AA failed pixels inside any `8x8` sliding `windowSize` exceed `max_window_failures` (default `0` strict, `<= 2` cross-backend GPU/CPU) or if tile 8-bit Wang SSIM (`C1 = 6.5025`, `C2 = 58.5225`) drops below `0.998`. These are the `Tolerant` and `CrossBackend` profiles of section 2.5; their numbers are provisional until calibrated there. | [mapbox/pixelmatch](https://github.com/mapbox/pixelmatch), [egui_kittest](https://docs.rs/egui_kittest) |

### 2.2 Machine-Checkable WCAG 2.2 AA/AAA & Linux AT-SPI2 Rules Checked Every Frame

1. **W3C May-2021 sRGB Relative Luminance & Contrast (`WCAG 2.2 SC 1.4.3` / `1.4.11`)**:
   - Precomputed 256-entry `Q24` LUT for exact piecewise linearization (`c <= 0.04045 -> c / 12.92`, else `((c + 0.055) / 1.055)^2.4`, [W3C Relative Luminance](https://www.w3.org/TR/WCAG21/relative-luminance.html)) -> $L = 0.2126R + 0.7152G + 0.0722B$ -> $CR = (L_{\max} + 0.05)/(L_{\min} + 0.05) \ge 4.5:1$ (normal text), $\ge 3.0:1$ (large text `>= 18pt` / `14pt` bold & interactive UI borders/icons), or $\ge 7.0:1$ (AAA profile).
2. **WCAG 2.2 SC 2.5.8 Target Size Minimum (Level AA) & SC 2.5.5 (Level AAA)**:
   - Every enabled pointer target's bounding box `(w, h)` in the access snapshot (what `org.a11y.atspi.Component.GetExtents` would return) at `dpi_scale_q8` satisfies `w, h >= 24` logical px (`44` px in AAA mode) **OR** its `24 px`-diameter center circle intersects neither any adjacent target's bounding box nor any other undersized target's `24 px` circle (`wcag22_sc258_target_ok(w, h, center_dx, center_dy, nb_w, nb_h, dpi_scale_q8)`, called once per nearby target; every call must return `true`, [W3C Understanding 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html))!
3. **WCAG 2.2 SC 2.4.11 Focus Not Obscured (AA) & SC 2.4.13 Focus Appearance (AAA)**:
   - `Tab`-focusing every control verifies its hit rect is not `100%` occluded by sticky headers/toasts (`SC 2.4.11` AA; `0%` occluded for `SC 2.4.12` AAA), and—in AAA audit mode—diffs the unfocused vs focused framebuffer around the control to verify that pixels changing contrast by `>= 3.0:1` cover `>= 4w + 4h - (16 - 4\pi)r` (area of a `2px`-thick perimeter). A `2px` line flush against the inside of the outer edge covers only `4w + 4h - 16` px but W3C counts it as a passing perimeter, so the auditor accepts it by position; a `2px` line inset further than that fails and needs `3px` ([W3C Understanding 2.4.13](https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html)).
4. **Linux AT-SPI2 (`org.a11y.atspi.Cache`) Structural Invariants**:
   - Zero `ATSPI_STATE_INVALID` or `ATSPI_STATE_DEFUNCT` live nodes; `FOCUSED => FOCUSABLE`; `ACTIVE` forbidden on `FOCUSABLE`/`SELECTABLE` widgets ([at-spi2-core Accessible](https://gnome.pages.gitlab.gnome.org/at-spi2-core/devel-docs/doc-org.a11y.atspi.Accessible.html)); non-empty short `Name` on every interactive role; and complete finite `Tab` / `Shift+Tab` traversal with zero involuntary focus traps!
5. **Rule table.** The four items above are checked as the rules below. "Frame" rules run on every `pump()`; "audit point" rules run when a test calls `audit_wcag()` and once after every `pump_and_settle_bounded`, because they render the scene a second time. All sizes are logical pixels (the surface's pixels divided by the scale), which is the CSS-pixel unit WCAG uses.

| Rule id | Criterion (level) | When | Exact rule |
| :--- | :--- | :---: | :--- |
| `name-role` | SC 4.1.2 (A) | frame | Every node with an action or state `FOCUSABLE` has a role other than unknown and a name that is not empty after trimming white space; state bits satisfy `atspi_node_invariants_ok`. |
| `target-size` | SC 2.5.8 (AA), SC 2.5.5 (AAA) | frame | Every node that is enabled, showing and has a pointer action is at least `24 x 24` (`44 x 44` for AAA), or passes `wcag22_sc258_target_ok` against every other such node whose bounds lie within `24` px of its centre circle (found through a `48` px grid, not by comparing all pairs). Exempt without a waiver: a link whose parent is a text paragraph (the inline exception). The "equivalent control" and "essential" exceptions cannot be decided by a machine and need a waiver naming the node and the reason. |
| `keyboard` | SC 2.1.1 (A), SC 2.1.2 (A) | audit point | From the first focusable node, `n + 1` presses of `Tab` (`n` = number of tab stops) return to the start, and the set visited equals the set of showing, enabled, focusable nodes, a container flagged as managing its own focus (tree, list, tab bar, toolbar) counting as one stop whose children are reached with the arrow keys. `Shift+Tab` visits the reverse order. With a modal dialog open the ring stays inside it, and `Esc` closes it and returns focus to the node that opened it. |
| `contrast-text` | SC 1.4.3 (AA), SC 1.4.6 (AAA) | audit point | For each glyph run of the frame's scene: foreground is the run's colour composited over the background; background is taken from a second FB render of the same scene with glyph runs removed, inside the run's ink rectangle. The run's contrast is the lowest ratio that at least `1%` of those pixels (and at least `4`) share. Required: `4.5:1`, or `3:1` for large text (size `>= 24` px, or `>= 18.67` px with weight `>= 700`); AAA: `7:1` and `4.5:1`. |
| `contrast-nontext` | SC 1.4.11 (AA) | audit point | For a focusable control that paints a border or a fill of its own: that colour against the pixel just outside its bounds is at least `3:1` on some edge. A control with neither is covered by `contrast-text`. This is an approximation of the criterion and is reported as a warning unless `--wcag-strict` is given. |
| `focus-visible` | SC 2.4.7 (AA) | audit point | The frames before and after a control takes focus differ inside its bounds grown by `8` px. |
| `focus-not-obscured` | SC 2.4.11 (AA), SC 2.4.12 (AAA) | audit point | Sample the focused control's bounds on a `4` px grid. A sample is hidden when it is outside the viewport or an ancestor's clip, or when a scene command with alpha `>= 128` belonging to a node that is neither the control, its descendant nor its ancestor is painted over it later. AA fails when every sample is hidden; AAA fails when any is. |
| `focus-appearance` | SC 2.4.13 (AAA) | audit point | Count the pixels, inside the bounds grown by `8` px, whose colour before and after focus differs by `>= 3:1`. With the count `n` in logical pixels, width `w`, height `h` and corner radius `r`: `1000 n >= 4000 (w + h) - 3434 r`. The flush-inside case of item 3 is accepted by position. |

   Contrast is decided without division: with `L` the `Q24` luminance, `ratio >= a/b` is `b (20 L_max + 2^24) >= a (20 L_min + 2^24)` in `int64`. The 256-entry linearization table is a committed file generated by `tools/gen_srgb_q24_lut.py`, and a test recomputes it.

   Not checked, because no machine rule decides them: text alternatives' quality (1.1.1), meaning and reading order (1.3.x, 2.4.3), use of colour (1.4.1), timing (2.2.x), flashing (2.3.1), headings and labels (2.4.6), and everything in principle 3. A pass by this auditor is evidence for the rules above and is not a WCAG conformance claim; reports say so.

### 2.3 Dependencies, Layering and Build Order

`npktest-ui` imports `npkgui`, `npkrender-scene`, `npkrender-fb`, `npkimg`, `npkcompress` and, from `npkbus`, only the pure AT-SPI numbering and node types of `PORT-BUS-09`. It opens no bus connection. `npkrender-gpu` and `npkvulkan` are built before it and linked through `npkrender-scene`, and the harness calls neither: the driver's path, environment and deadlines go in `RendererDesc.gpu`, the helper's process id comes from `renderer_gpu_helper_pid`, and the painted commands with their node ids are read through `renderer_scene_view` (all `PORT-RGUI-11`). It does not import `npkvideo`, `npkdocview`, `npkterm` or `npkaudio`:

- The failure report is escaped Markdown text plus PNG files. Any Markdown viewer shows it, including `npkdocview` through the F4 bridge; writing it needs no document engine.
- Replay frames are QOI images (`npkimg`, `PORT-IMG-05`) in LZ4 frames (`npkcompress`, `PORT-CMP-10`). No video container is involved (section 2.7).
- Tests of `TerminalAnvil`, `DocViewAnvil` and `VideoViewAnvil` live in the repositories that own those widgets and in the F4 bridge. They import this harness; this harness does not import them.

Consequences for the build order. The harness can be built as soon as `npkgui` is, in parallel with `npkterm`, `npkvideo` and `npkdocview`, so those repositories can use it for their own widget tests instead of waiting for the capstone. Nothing that those three need is delayed by it. The tier number in `roadmap/PHASE0-CHECKLIST.md` is left as the stack assigned it; the owner decides whether to renumber.

Inside the repository the layers are, from the bottom: the pixel core (`src/contracts/`, `src/perceptual/yiq_oklab_vysniauskas.npk`, the contrast and target-size arithmetic of `src/a11y_audit/wcag22_geometry_contrast.npk`), which imports nothing but `npkimg`; the stores and the bundle (`golden_store_confined.npk`, `qoi_lz4_replay_bundle.npk`), which add `npkcompress`; and the harness, locators, auditors and fuzzer, which add the toolkit and the renderers. `AT-TUI-01` checks the imports of the pixel core by search, so a lower-tier repository could take it as a test-only dependency later without pulling in the toolkit.

### 2.4 Time Contract: One Counter, Passed In

The harness owns one number, `VirtualClock.now_us`, starting at `0`. Under test nothing reads a clock: every component takes the time as an argument from whoever drives it, and the harness is the driver. A promise made at the capstone cannot provide this, since no library imports the capstone; each repository has to offer the entry point itself. What the harness uses, and what it requires of each owner:

| Time source | Owner and port | What the harness does |
| :--- | :--- | :--- |
| Toolkit timers, animations, cursor blink, key repeat, chord and double-click intervals, tooltip delays, clipboard deadlines | `npkgui` `HeadlessTestHost` (`PORT-TK-02`, `WP-TK-06`): set the time, ask for the next deadline, fire what is due; no `timerfd` in this host | drives it from `now_us` |
| Tasks | `npkgui`: a single-threaded mode that runs ready tasks until none can run | runs it after every timer batch |
| Frame time seen by widgets | `npkgui`: the frame context carries the time; widgets have no other source | frame `k` is at `k * 1,000,000 / refresh_hz` (integer division from the index, so no drift accumulates) |
| Desktop-bus deadlines | `npkbus`: every entry point takes `now_ns` (its section 2.4) | passes `now_us * 1000` |
| Renderer | `npkrender-scene`, `npkrender-fb`: a frame's pixels do not depend on time or on thread count | renders with one FB thread |
| Vulkan helper process | `npkvulkan`: replies arrive in real time | waits for the reply without advancing `now_us`; a real-time watchdog in the runner bounds the wait |
| Terminal, audio, video widgets (tested in their own repositories) | `npkterm`: scripted PTY bytes and the `DECSET 2026` watchdog on frame time; `npkaudio`: `OfflineAudioSink` advanced by explicit calls; `npkvideo`: `VideoTick` filled by the caller, software decoder, `video_worker_step` | their tests pass `clock_now_us(harness)` |

`pump_us(dt)` advances to `target = now_us + dt`. A negative `dt`, or a `target` beyond `HarnessConfig.max_virtual_us` (default 24 hours), is the error `ETuiClockRange`; nothing is clamped silently. Until `now_us == target` it repeats: move `now_us` to the earliest of the next timer deadline, the next scripted input time, the next frame time and `target`; fire due timers in `(deadline, TimerId)` order; deliver due scripted input in the order it was queued; run ready tasks until none can run (more than `HarnessConfig.max_task_steps`, default `100,000`, is `ETuiTaskRunaway`); if a frame is due and anything is dirty, lay out, paint, read back and run the frame rules of section 2.2. `pump()` advances to the next frame time and always renders.

`pump_and_settle_bounded(max_us)` pumps frame by frame until the UI is settled: no scripted input left, no task ready, nothing dirty, no animation running, and no timer pending other than those the toolkit tags perpetual (cursor blink, indeterminate spinner). It returns the number of frames. If `max_us` of virtual time passes first (default `10 s`) it fails `ETuiSettleTimeout` and names each pending timer and animation with its owner node, which is what makes a hung settle diagnosable.

Two real-clock reads exist in the repository, both in `src/bin/npktest_ui_cli.npk`: the per-test watchdog and the durations in the summary. `scripts/check_time_sources.sh <dir> <allowlist>` searches a source tree for `mono_now`, `suspend_until`, `timerfd`, `clock_gettime`, `clock_nanosleep` and `nanosleep` outside the files an allowlist names; `AT-TUI-23` runs it on this repository, and other repositories can run it on theirs.

### 2.5 Goldens, Comparison Profiles and the Two Backends

A stored golden is always a frame of the framebuffer backend. That renderer is integer arithmetic and is specified to give the same bytes at `-O0` and `-O2` and on every supported machine (`npkrender-fb`'s own gates check that), so a golden is compared exactly: the `XXH64` of the `Bgra8Premul` pixels against the manifest. The differ of section 2.1 runs only after a mismatch, to produce the heatmap and to say what kind of change it is.

Frames from `lavapipe` are never stored. In `DualLockstep` mode each `lavapipe` frame is compared with the framebuffer frame of the same step. A Mesa upgrade can therefore change the result of a cross-backend comparison and can never invalidate a golden. The report records the Mesa version the helper reported.

| Profile | Used for | Rule |
| :--- | :--- | :--- |
| `Exact` | stored goldens (default) | zero differing bytes |
| `Tolerant` | a golden a test marks with a written reason | YIQ `threshold = 0.1`, pixels classed as anti-aliasing ignored, `max_window_failures = 0`, tile SSIM `>= 0.998` |
| `CrossBackend` | `lavapipe` against framebuffer | as `Tolerant` with `max_window_failures <= 2`, plus: for every `64 x 64` tile the mean of the signed luma difference lies within `[-2, 2]` |

The per-pixel test alone is too weak for whole-area errors: at `threshold = 0.1` a uniform grey shift of `26` levels out of `255` passes every pixel, and the first failing shift is `27`. The tile mean in `CrossBackend` exists for that case (wrong gamma, wrong blend, an alpha error).

The `Tolerant` and `CrossBackend` numbers are provisional. `WP-TUI-13` calibrates them on a committed corpus (`tests/corpus/diff/`): frame pairs from both backends of correct scenes (text at four sizes, rounded rectangles, shadows, gradients, icons), which must pass, and the same scenes with seeded defects (a border moved `1` px, a `6 x 6` dot removed, coverage wrong by one step in eight, sRGB treated as linear), which must fail. The calibrated values are then frozen in `test_types.npk`. If no values separate the two sets, `CrossBackend` falls back to its structural part (window failures and tile mean) and the report says so. SSIM is computed on 8-bit luma over the `8 x 8` blocks of a tile, with integer sums and a cross-multiplied comparison. The OKLab/HyAB metric is deferred: no test of the first release needs it.

Keys and files. A golden is `goldens/<suite>/<test>/<step>@<scale_120>-<theme>.png` and has a line in `goldens/MANIFEST.tsv` (path, width, height, pixel `XXH64`, font-set hash, profile and its reason), sorted by path so that merges are line by line. PNGs are written by `npkimg` (`PORT-IMG-07`) with fixed filter and compression settings and no time chunk, so the same pixels give the same file.

Update workflow. A run never overwrites a committed golden. A mismatching or missing golden writes the new image under `goldens/.pending/` and fails the test (`GoldenMismatch`, `GoldenMissing`). `--update-goldens` is refused when the environment variable `CI` is set. `npktest-ui goldens accept <pattern>` moves pending images into place and rewrites the manifest; `goldens orphans` lists manifest entries that no test asked for in a full run. Accepting is a person's decision made on the heatmap: the watch stream and any tool that drives the runner for an AI agent can run tests and read reports, and cannot accept.

### 2.6 Pinned Environment and Fonts

A frame is a function of the test and of `HarnessConfig`, and of nothing on the machine. The harness fixes: surface size, `scale_120`, theme (light, dark or high contrast, named by the test), `FontSourcePolicy::BundledOnly`, greyscale glyph anti-aliasing, locale and text direction, reduced motion off, text scale `1.0`. The application under test is started with an empty environment and no access to `HOME`, `/etc/fonts` or `/usr/share/fonts`.

Fonts come from two places, both identified by hash. The default families are the ones `npkgui` bundles (its fonts blueprint, `WP-25`); which families those are is the owner's choice there, and this harness uses the same files. `assets/fonts/` here holds only the faces tests need beyond that set: one Arabic, one Hebrew, a CJK subset and a COLRv1 emoji subset, each under OFL-1.1 or Apache-2.0 with its licence file beside it. `assets/fonts/MANIFEST.tsv` lists file, family, version, licence, size, SHA-256 and `XXH64`; subsets also list the command and the code-point list that made them. The loader checks each file's `XXH64` before use and fails `ETuiFontSetMismatch` otherwise; CI checks the SHA-256 column with `sha256sum -c`. The directory is limited to `8 MiB`. The hash of the whole set is part of every golden's manifest line, so replacing a font marks every affected golden stale instead of failing them one by one.

`lavapipe` is used only when its ICD manifest is found, either at a path the test configuration names or by globbing `lvp_icd*.json` under the loader's `icd.d` directories such as `/usr/share/vulkan/icd.d/` (the file is `lvp_icd.json` on some distributions and `lvp_icd.x86_64.json` on others; `npkvulkan`'s `WP-VK-24` finds it the same way); otherwise every `lavapipe` test reports `SKIPPED: lavapipe` and the framebuffer tests still run. The helper is started with `VK_DRIVER_FILES` (and the older `VK_ICD_FILENAMES`) naming that one manifest, implicit layers disabled (`VK_LOADER_LAYERS_DISABLE=~implicit~`) and `LP_NUM_THREADS=1`. Both variables are in `npkvulkan`'s `env_block` allowlist; the harness passes them in `RendererDesc.gpu.env`. Frames are read back through `RenderBackend::readback_bgra8` (`PORT-RGUI-07`); no window-system surface and no `VK_EXT_headless_surface` is used.

### 2.7 Event Trace and the `.npkreplay` File (`PORT-TUI-12`)

This repository is the only owner of the `.npkreplay` format. `npkvideo` owns QOI-Stream in Matroska and nothing here reads or writes it; a `.npkreplay` contains no Matroska. A tool that wants a replay as a video (the IDE's test pane) reads frames with `open_npkreplay_bundle` and shows them, or hands them to `npkvideo`'s recorder; that conversion belongs to the F4 bridge.

The file is little-endian. Header, `32` bytes: magic `NPKRPLY\0`; `format_version` (`u16`, now `1`); `event_schema_version` (`u16`, now `1`); `flags` (`u32`); `section_count` (`u32`); `u32` zero; `XXH64` of the preceding `24` bytes. Then `section_count` sections, each a `32`-byte header (four-character tag; `u32` flags, bit `0` meaning LZ4 frame; `u64` stored length; `u64` raw length; `XXH64` of the raw bytes) and the payload padded to `8` bytes.

| Tag | Content | Present |
| :--- | :--- | :--- |
| `CONF` | `HarnessConfig`, PRNG seed, font-set hash, harness version, the toolkit's version string | always |
| `EVNT` | the event trace | always |
| `HASH` | per rendered frame: virtual time and pixel `XXH64` | always |
| `FAIL` | failing step, failure key, message, rectangles | on failure |
| `ACCS` | the access-tree snapshot at the failing step | on failure |
| `REPR` | source text of a stand-alone Nitpick test that replays the shrunk trace | after shrinking |
| `FRAM` | frames as QOI images, each with its frame index | the expected and actual frame on a golden failure; every frame only with `--record-frames` |

An event is `u32` microseconds since the previous event, `u16` kind, `u16` payload length, payload. Kinds: pointer move, button down and up, wheel (`value120`), key down and up (key code, keysym, modifiers, repeat flag), committed text, IME start, update, commit and cancel, resize, scale change, window focus, clipboard content, driver-fault injection, time advance, frame marker. Coordinates are in `1/64` logical pixel.

Versions. A reader refuses a `format_version` it does not know (`ETuiReplayVersion`) and skips a section whose tag it does not know. `event_schema_version` rises whenever a kind is added or a payload changes; a reader refuses a newer schema and upgrades an older one through a table kept with the event definitions, so old bundles in a bug tracker stay replayable. A replay whose `HASH` section disagrees with the frames it produces reports `ReplayDiverged` with the first differing frame, which is how a change in the toolkit shows up as distinct from the recorded failure.

Limits checked before any allocation: file `1 GiB`, raw section `256 MiB`, frame `8192 x 8192`, `1,000,000` events, strings `64 KiB`. A section is never expanded beyond its declared raw length, and its `XXH64` is verified after expansion. A bundle is capped at `HarnessConfig.max_bundle_bytes` (default `64 MiB`); when frames would exceed it the oldest are dropped first and the header flag `frames_truncated` is set. Bundles are written through the confined store of `PORT-TUI-08`.

### 2.8 Stateful Fuzzing and the Shrinker (`PORT-TUI-11`)

Nitpick has no annotations of the form `@invariant()` and no closures. A model is a type that implements `trait:UiModel` (`actions_valid` filling a bounded list from the model state, `apply` advancing the model, `check` comparing the model with the harness) and a `setup` function value that builds a fresh application; the fuzzer is generic over it. The generator is xoshiro256** seeded from `--seed`, and every failure prints the seed.

The unit of deletion is an atom, so pairing holds by construction and is not repaired afterwards: a key tap (down and up), a whole pointer gesture (down, moves, up), a whole IME composition (start to commit or cancel), one resize, one time advance, one fault injection. Interior pointer moves and typed characters are sub-atoms that a later pass may remove.

1. **Failure key.** A failure is identified by the rule or assertion id and its kind. A candidate trace counts as failing only with the same key. A different failure found on the way is recorded as a separate finding and is not followed.
2. **Flakiness check.** The original trace is replayed twice more from a fresh `setup`. Unless both replays fail with the same key the result is `Flaky`: the unshrunk bundle is written and no shrinking is attempted.
3. **Delta debugging** (Zeller and Hildebrandt's `ddmin`) over the atom list. With `n` chunks (initially `2`): try the trace without each chunk in turn; on the first that still fails keep it and set `n = max(n - 1, 2)`; if none does and `n` is less than the number of atoms, double `n` (at most the number of atoms); otherwise stop. `next_shrunk_pair_count(count, chunk)` is `count - min(chunk, count)`: it never goes below zero and is smaller than `count` whenever both arguments are positive. A trace of zero or one atom is returned unchanged.
4. **Simplification passes**, in this order, each by halving: remove interior pointer moves; shorten typed text; reduce each time advance to one frame, then to zero; move pointer coordinates to the centre of the target node.
5. **Termination.** Every accepted step lowers the pair (number of atoms, total payload bytes) in lexicographic order, so the loop ends; that pair is the loop's `decreases` measure. Independently, shrinking stops after `HarnessConfig.max_shrink_replays` replays (default `2,000`) and returns the best trace so far marked `ShrinkIncomplete`. The gate counts replays, not seconds.

Fault injection is limited to what can be built. The harness can kill or stop the Vulkan helper (`SIGKILL`, or `SIGSTOP` for a hang) through the process id the renderer gives it (`renderer_gpu_helper_pid`, `PORT-RGUI-11`), and can close a scripted desktop-bus peer. It cannot inject `ENOMEM`, because an allocation failure in Nitpick is a trap with no error path to test, and it does not inject `EINTR`, because the headless host makes no blocking system call. A fault in another repository's helper (the audio helper, for instance) is injected by that repository's own tests through the same call, which takes any process handle.

### 2.9 Test Registry, Runner and Parallel Execution

A suite is an executable. It holds an explicit table of `TestEntry { name, run, tags }`, `run` being a function value, because the language has no reflection to discover tests; `tui_main(table)` parses the arguments and runs.

- **Sharding.** `--shard=i/N` selects the tests with `XXH64(name) mod N == i`, which is independent of table order and stable when tests are added.
- **Workers.** `--jobs=N` (default: the number of CPUs in the affinity mask) starts `N` worker processes of the same executable. A worker runs its tests one after another on one thread and writes a line to its pipe before and after each test. Each worker has its own Vulkan helper.
- **Crashes.** A trap ends the worker. The runner marks the test that was running as `Crashed`, with the worker's exit code, and starts a new worker for the tests that remain. One crashing test therefore costs one test.
- **Watchdog.** A test that exceeds `--timeout-ms` of real time (default `60,000`) has its worker killed and is reported `TimedOut`.
- **Output.** Results are merged in test-name order. With `--deterministic-report` durations are omitted and the JUnit and JSON summaries are byte-identical for any `--jobs`. Pending goldens are one file per test; the manifest is rewritten only by `goldens accept`, never during a run.
- **Exit status.** `0` all passed; `1` a test failed; `2` usage; `3` nothing failed but something was skipped and `--no-skips` was given.

## 3. Repository Layout & Frozen 12-Port Contract (`PORT-TUI-01..12`)

Aligning directly with `LICENSE`, `README.md`, `research/`, `roadmap/`, and `src/` in `shaglama/npktest-ui` (`8aabfed`):

```
npktest-ui/
├── LICENSE                                  # Existing Apache-2.0
├── README.md                                # Headless Linux UI harness, perceptual diff, WCAG 2.2 & QOI+LZ4 shrinking guide
├── nitpick.toml                             # Pure Nitpick (--extra-picky=no-wildx); imports npkgui, npkrender-scene, npkrender-fb, npkbus (types only), npkimg, npkcompress; npkrender-gpu and npkvulkan come with npkrender-scene
├── assets/
│   └── fonts/                               # Test-only OFL/Apache faces beyond npkgui's bundled set + MANIFEST.tsv (section 2.6)
├── goldens/                                 # WP-TUI-14: self-test goldens (FB frames) + MANIFEST.tsv; .pending/ is never committed
├── research/
│   └── NPKTEST-UI-MASTER-BLUEPRINT.md       # This master blueprint
├── roadmap/
│   ├── MILESTONES.md                        # Track A..F parallel execution checklist & CVE/CI pitfall ledger
│   └── PERF-BASELINE.md                     # WP-TUI-27: reference machine and baselines of the timed gates
├── scripts/
│   ├── build.sh                             # npkc --extra-picky=no-wildx builder (libnpktest_ui + npktest-ui CLI runner)
│   ├── verify_seed.sh                       # Phase-0 seed -O0/-O2 parity + NIKOS SAFE gate
│   ├── verify_nikos_all.sh                  # NIKOS & npkprove gate across all 12 ports
│   ├── check_time_sources.sh                # WP-TUI-02: finds clock reads outside an allowlist (section 2.4)
│   └── run_headless_selftest_ci.sh          # Zero-X11/Wayland, 64MiB-/dev/shm-safe framebuffer + lavapipe self-test suite
├── tools/
│   └── gen_srgb_q24_lut.py                  # WP-TUI-15: generates src/a11y_audit/srgb_q24_lut.npk
├── src/
│   ├── bin/
│   │   └── npktest_ui_cli.npk               # WP-TUI-25: Parallel CLI runner, shards & JUnit/JSON summary
│   ├── contracts/
│   │   ├── test_types.npk                   # PORT-TUI-01: HarnessConfig, BackendMode (FbCpu, VkLavapipe, DualLockstep), ComparisonProfile, VirtualClock, TestEntry, ETui*
│   │   └── assertion_report.npk             # PORT-TUI-02: DiffVerdict, A11yViolation, WcagLevel (AA, AAA), ShrunkTraceReport
│   ├── harness/
│   │   ├── virtual_clock_pump.npk           # PORT-TUI-03: FakeAsync pump(), pump_us(), pump_and_settle_bounded() (perpetual-ticker aware!)
│   │   ├── dual_backend_lockstep.npk        # WP-TUI-05: npkrender-fb <-> lavapipe lockstep harness
│   │   └── headless_surface_host.npk        # PORT-TUI-04: Zero-/dev/shm heap FB host + pinned lavapipe offscreen VkImage readback + pinned font loader
│   ├── locators/
│   │   ├── atspi_semantic_query.npk         # PORT-TUI-05: Semantic locators over the in-process access snapshot (by_role_name, by_label, by_anvil_id)
│   │   ├── scenario_steps.npk               # WP-TUI-09: Declarative (Locator, Action, Expect) scenario steps
│   │   └── synthetic_input_driver.npk       # PORT-TUI-06: HiDPI (1.0x..2.0x) pointer/drag/wheel, XKB key chords, clipboard & IME preedit injector
│   ├── perceptual/
│   │   ├── yiq_oklab_vysniauskas.npk        # PORT-TUI-07: 64x64 SIMD tile cull + integer YIQ / OKLab-HyAB + Vysniauskas (2009) 3x3 AA + Wang SSIM
│   │   └── golden_store_confined.npk        # PORT-TUI-08: openat2 workspace-confined npkimg PNG golden store, manifest, .pending staging & heatmap writer
│   ├── a11y_audit/
│   │   ├── srgb_q24_lut.npk                 # WP-TUI-15: generated 256-entry Q24 sRGB linearization table
│   │   ├── wcag22_geometry_contrast.npk     # PORT-TUI-09: W3C 0.04045 sRGB LUT, SC 2.5.8 24px target+circle solver, SC 2.4.11 & SC 2.4.13 focus auditor
│   │   └── atspi_tree_tabring.npk           # PORT-TUI-10: Per-frame AT-SPI2 state bitset verifier + modal-aware finite Tab/Shift+Tab cycle prover
│   └── fuzz_replay/
│       ├── stateful_shrinker.npk            # PORT-TUI-11: Lockstep ReferenceStateMachine + paired-event shrinker + EDriverFault chaos injector
│       ├── chaos_injector.npk               # WP-TUI-22: Helper-process kill and stop (SIGKILL, SIGSTOP) at a chosen frame phase; scripted bus-peer loss
│       ├── report_watch_stream.npk          # WP-TUI-24: Escaped Markdown report & AF_UNIX-only watch stream
│       └── qoi_lz4_replay_bundle.npk        # PORT-TUI-12: .npkreplay writer/reader (section 2.7: trace, hashes, QOI+LZ4 frames, shrunk .npk test)
└── tests/
    ├── corpus/diff/                         # WP-TUI-13: calibration frame pairs, correct and with seeded defects (section 2.5)
    ├── test_yiq_aa_and_ssim_precision.npk   # Proves 1-LSB Slug vs FB AA passes while 1px shifted border & missing 6x6 status dot fail!
    ├── test_wcag22_and_atspi_auditor.npk    # Verifies SC 2.5.8 20x20+4px pass / 0px fail / wide neighbor 1px away fail, SC 2.4.13 2px inset fail, & unnamed button catch
    ├── test_stateful_shrink_and_chaos.npk   # Shrinks 250-step random drag+GPU-SIGKILL crash down to minimal <= 5-step paired reproducer
    └── test_lavapipe_and_64m_shm_ci.npk     # Runs 4K dual-backend lockstep inside a strict 64 MiB /dev/shm cap with 0 SIGBUS!
```

| Port ID | Module Path | Exported Contracts | Consumers |
| :--- | :--- | :--- | :--- |
| **`PORT-TUI-01`** | `src/contracts/test_types.npk` | `HarnessConfig`, `BackendMode`, `ComparisonProfile`, `VirtualClock`, `DpiMatrix`, `TestEntry`, `ETui*` | All `npktest-ui` modules, every suite, `npkforge` |
| **`PORT-TUI-02`** | `src/contracts/assertion_report.npk` | `DiffVerdict`, `A11yViolation`, `WcagLevel`, `ShrunkTraceReport` | `PORT-TUI-07..12`, `npkforge` Test Pane |
| **`PORT-TUI-03`** | `src/harness/virtual_clock_pump.npk` | `virtual_clock_advance_us`, `clock_now_us`, `UiHarness::pump`, `pump_us`, `pump_and_settle_bounded` | All widget & IDE test suites, including those of `npkterm`, `npkvideo` and `npkdocview` |
| **`PORT-TUI-04`** | `src/harness/headless_surface_host.npk` | `HeadlessFbHost`, `HeadlessLavapipeVkHost` (offscreen `VkImage` readback), `PinnedFontSet` | `PORT-TUI-03`, `PORT-TUI-07` |
| **`PORT-TUI-05`** | `src/locators/atspi_semantic_query.npk` | `Locator` (`by_role_name`, `by_label`, `by_text`, `by_anvil_id`), `expect_visible` | All test suites, `npkforge` (its MCP tool `ide.test.run_ui`, which waits for a human confirmation in the IDE before each run) |
| **`PORT-TUI-06`** | `src/locators/synthetic_input_driver.npk` | `click`, `drag_paired`, `type_utf8`, `send_chord`, `ime_preedit`, `set_dpi_scale` | `PORT-TUI-11`, all widget test suites |
| **`PORT-TUI-07`** | `src/perceptual/yiq_oklab_vysniauskas.npk` | `yiq_perceptual_delta_scaled`, `is_vysniauskas_aa_pixel`, `diff_frames_tiled` | `PORT-TUI-08`, `PORT-TUI-12`, `npkforge` |
| **`PORT-TUI-08`** | `src/perceptual/golden_store_confined.npk` | `expect_golden_match`, `GoldenManifest`, `golden_accept_pending`, `write_diff_heatmap_png` (`openat2` confined) | All visual regression tests, the CLI |
| **`PORT-TUI-09`** | `src/a11y_audit/wcag22_geometry_contrast.npk` | `wcag22_sc258_target_ok`, `audit_contrast_srgb`, `audit_focus_sc2411_sc2413` | `PORT-TUI-03`, `PORT-TUI-10` |
| **`PORT-TUI-10`** | `src/a11y_audit/atspi_tree_tabring.npk` | `atspi_node_invariants_ok`, `audit_atspi_cache_snapshot`, `prove_tab_ring_finite` | `PORT-TUI-03`, `npkforge` A11y Audit |
| **`PORT-TUI-11`** | `src/fuzz_replay/stateful_shrinker.npk` | `trait:UiModel`, `UiStateMachine`, `next_shrunk_pair_count`, `fuzz_and_shrink_ui`, `inject_driver_fault` | Chaos & property-based UI tests |
| **`PORT-TUI-12`** | `src/fuzz_replay/qoi_lz4_replay_bundle.npk` | `write_npkreplay_bundle`, `open_npkreplay_bundle`, `replay_bundle`, `emit_escaped_report` (earlier `emit_escaped_docview_report`) | `npkforge` test pane, the F4 bridge (`PORT-F4I-03`) |

## 4. Parallel 28-Work-Package Execution Matrix (`WP-TUI-01..28`, 6 Concurrent Tracks)

- **Track A (`WP-TUI-01..05`) — Contracts, `FakeAsync` Virtual Clock & Compositor-Free FB / `lavapipe` Offscreen Host**
- **Track B (`WP-TUI-06..09`) — Semantic AT-SPI2 Locators & HiDPI / IME / Keyboard Synthetic Input Driver**
- **Track C (`WP-TUI-10..14`) — `64x64` Tile-Hashed YIQ / OKLab-HyAB + Vyšniauskas AA Differ & Confined Golden Store**
- **Track D (`WP-TUI-15..19`) — Automated Per-Frame WCAG 2.2 AA/AAA & Linux AT-SPI2 Tree / Tab-Ring Auditor**
- **Track E (`WP-TUI-20..24`) — Stateful Property-Based Fuzzer, Paired-Event Shrinker & `QOI+LZ4` `.npkreplay` Artifacts**
- **Track F (`WP-TUI-25..28`) — CLI Runner, NIKOS / `npkprove` Soundness Proofs & `64 MiB` `/dev/shm` Container CI**

A WP writes only the files its row names, plus a unit test of its own at `tests/unit/<WP ID>.npk`. Where rows share a file (`part 1`, `part 2`, ...), each part depends on the one before it, so two of them never run at the same time. Goldens of a WP's own tests go under `goldens/<WP ID>/`, and `goldens/MANIFEST.tsv` holds one line per golden and is rewritten only by `goldens accept`, so two WPs never edit the same line.

| WP ID | Track | Work Package Title | Exclusive Writable File(s) | Primary Deliverables | Prerequisites | Verification Gate |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| **`WP-TUI-01`** | A | Skeleton Init, Test Fonts & Contracts (`PORT-TUI-01`, `02`) | `nitpick.toml`, `scripts/build.sh`, `scripts/verify_seed.sh`, `assets/fonts/*`, `src/contracts/test_types.npk`, `src/contracts/assertion_report.npk` | `nitpick.toml`; the test-only faces and `assets/fonts/MANIFEST.tsv` of section 2.6; `test_types.npk` (`HarnessConfig` with every limit and default named in section 2, `ComparisonProfile`, `TestEntry`, `ETui*`); `assertion_report.npk` | Repo `8aabfed` | `AT-TUI-01` |
| **`WP-TUI-02`** | A | `FakeAsync` Microsecond Virtual Clock & Ticker Registry (`PORT-TUI-03`) | `src/harness/virtual_clock_pump.npk`, `scripts/check_time_sources.sh` | The pump of section 2.4: `virtual_clock_advance_us`, `clock_now_us`, `pump()`, `pump_us()` with its fixed order and range errors, perpetual-animation tags (`CursorBlink`, `Spinner`), `pump_and_settle_bounded` with a timeout report that names the pending timers; the time-source search script | `WP-TUI-01` | `AT-TUI-02`, `AT-TUI-23` |
| **`WP-TUI-03`** | A | Zero-`/dev/shm` Headless `npkrender-fb` Surface Host | `src/harness/headless_surface_host.npk` (part 1) | Anonymous-heap `Bgra8Premul` 4K framebuffer host that creates no file under `/dev/shm` (Docker's `64 MiB` cap cannot reach it), one renderer thread, and the pinned environment and font binder of section 2.6 with the `XXH64` check | `WP-TUI-02` | `AT-TUI-03`, `AT-TUI-05` |
| **`WP-TUI-04`** | A | Headless Mesa `lavapipe` Offscreen `VkImage` Readback Host (`PORT-TUI-04`) | `src/harness/headless_surface_host.npk` (part 2) | Finds the `lavapipe` ICD manifest or reports `SKIPPED: lavapipe`; starts the helper with `VK_ICD_FILENAMES`/`VK_DRIVER_FILES` naming it, implicit layers off and one rasterizer thread; reads frames back through `RenderBackend::readback_bgra8` (`0` WSI surface needed) | `WP-TUI-03` | `AT-TUI-04` |
| **`WP-TUI-05`** | A | Dual-Backend (`npkrender-fb` <-> `npkrender-gpu` on `lavapipe`) Lockstep Harness | `src/harness/dual_backend_lockstep.npk` | Runs one scenario on the CPU and GPU backends (`ForceFramebuffer` and `ForceGpu`) step by step and compares each `lavapipe` frame with the framebuffer frame of the same step under `CrossBackend` (`PORT-TUI-07`); `lavapipe` frames are never stored as goldens | `WP-TUI-04`, `WP-TUI-13` | `AT-TUI-04`, `AT-TUI-11` |
| **`WP-TUI-06`** | B | In-Process Access-Snapshot Semantic Tree Query (`PORT-TUI-05`) | `src/locators/atspi_semantic_query.npk` | A recording `AccessSink` (`PORT-TK-15`) keeps the access tree in AT-SPI2 roles and states; `by_role_name`, `by_label`, `by_text`, and `by_anvil_id` escape-hatch locators query it with zero D-Bus round trips and list every candidate when a query is ambiguous | `WP-TUI-02` | `AT-TUI-06` |
| **`WP-TUI-07`** | B | Multi-Button Pointer, Smooth Drag, Wheel & Fractional HiDPI Injector | `src/locators/synthetic_input_driver.npk` (part 1) | Coordinate projection from the snapshot's node bounds (logical pixels) to surface pixels across `1.0x`, `1.25x`, `1.5x`, and `2.0x`; buttons, drags with interpolated moves, wheel `value120`, touch | `WP-TUI-06` | `AT-TUI-07` |
| **`WP-TUI-08`** | B | XKB Keyboard Chord, Paste & IME Preedit Driver (`PORT-TUI-06`) | `src/locators/synthetic_input_driver.npk` (part 2) | Key down, repeat (on virtual time) and up through the toolkit's keymap, modifier chords, CJK preedit composition commit/cancel, and the headless host's clipboard. Injected events are the toolkit's own `PlatformEvent` values, delivered to `HeadlessTestHost`, so widgets see what a display host would send. Encoding keys for a PTY (Kitty `CSI u`) is `npkterm`'s. | `WP-TUI-07` | `AT-TUI-07`, `AT-TUI-08` |
| **`WP-TUI-09`** | B | Declarative `(Locator, Action, Expect)` Scenario Step Builder | `src/locators/scenario_steps.npk` | `nornir-robotui`-style readable scenarios as plain data: an array of step values run by `run_scenario`, with no closures; usable in headless batch CI and through the live `AF_UNIX` watch stream | `WP-TUI-08` | `AT-TUI-06`, `AT-TUI-19` |
| **`WP-TUI-10`** | C | `64x64` `u64x4` SIMD Tile Equality Cull & Active-Tile Dirty Map | `src/perceptual/yiq_oklab_vysniauskas.npk` (part 1) | Fast-paths unchanged `64x64` tiles across `1080p` (`510` tiles) & `4K` (`2,040` tiles) by word comparison (time: `AT-TUI-09`) | `WP-TUI-01` | `AT-TUI-09` |
| **`WP-TUI-11`** | C | Integer Kotsarenko & Ramos YIQ Perceptual Metric | `src/perceptual/yiq_oklab_vysniauskas.npk` (part 2) | `yiq_perceptual_delta_scaled` (`max = 35,215`, matrix scaled by `10^6`, squares divided by `10^6`, weighted sum `(sum + 5·10^9) / 10^10`, as in the seed; `0` floats, `-O0 == -O2`). The fixed-point OKLab/HyAB distance is deferred. | `WP-TUI-10` | `AT-TUI-10` |
| **`WP-TUI-12`** | C | Vytautas Vyšniauskas (2009) `3x3` Anti-Aliased Slope Detector | `src/perceptual/yiq_oklab_vysniauskas.npk` (part 3) | `zeroes <= 2` + sign-change + `hasManySiblings` dual-image check, centered on each frame in turn, isolating 1-LSB Slug vs `4xN` glyph AA edges | `WP-TUI-11` | `AT-TUI-11` |
| **`WP-TUI-13`** | C | `8x8` Sliding-Window Failure Density, Tile Mean & 8-Bit Wang SSIM (`PORT-TUI-07`) | `src/perceptual/yiq_oklab_vysniauskas.npk` (part 4), `tests/test_yiq_aa_and_ssim_precision.npk`, `tests/corpus/diff/` | Rejects localized `>= 1px` border shifts / missing small icons even when global failure ratio is `< 0.01%`; the signed luma tile mean and integer SSIM of section 2.5; the calibration corpus and the frozen `Tolerant` and `CrossBackend` values | `WP-TUI-12` | `AT-TUI-10`, `AT-TUI-11` |
| **`WP-TUI-14`** | C | `openat2` Confined Golden Store & 3-Panel Heatmap Writer (`PORT-TUI-08`) | `src/perceptual/golden_store_confined.npk`, `goldens/` | Opens every path with `openat2` (`437`) and `RESOLVE_BENEATH \| RESOLVE_NO_SYMLINKS`, rejecting `..` and symlinks in any component (`O_NOFOLLOW` checks only the last one); golden keys, `MANIFEST.tsv`, `.pending/` staging, accept and orphan listing as in section 2.5; byte-reproducible PNGs and `(Expected \| Actual \| AA-Classified Heatmap)` images via `npkimg` | `WP-TUI-13` | `AT-TUI-12`, `AT-TUI-19`, `AT-TUI-25` |
| **`WP-TUI-15`** | D | W3C May-2021 (`0.04045`) `Q24` sRGB Luminance & Contrast Auditor | `src/a11y_audit/wcag22_geometry_contrast.npk` (part 1), `src/a11y_audit/srgb_q24_lut.npk`, `tools/gen_srgb_q24_lut.py` | The committed 256-entry `Q24` table and its generator; the division-free ratio test; rule `contrast-text` (second render without glyph runs; `4.5:1` AA / `7.0:1` AAA; the large-text classes) and the warning rule `contrast-nontext` (`3.0:1`) | `WP-TUI-03` | `AT-TUI-13` |
| **`WP-TUI-16`** | D | WCAG 2.2 SC 2.5.8 (`24x24` + Circle Spacing) & SC 2.5.5 (`44x44`) Solver | `src/a11y_audit/wcag22_geometry_contrast.npk` (part 2) | Rule `target-size`: `wcag22_sc258_target_ok` against each nearby target, passing that neighbor's own `(nb_w, nb_h)`, over all enabled pointer targets of the snapshot through a `48` px grid; the inline-link exemption; waivers with reasons | `WP-TUI-06`, `WP-TUI-15` | `AT-TUI-14` |
| **`WP-TUI-17`** | D | WCAG 2.2 SC 2.4.7 / 2.4.11 / 2.4.12 Focus Rules & SC 2.4.13 `2px`-Perimeter Auditor (`PORT-TUI-09`) | `src/a11y_audit/wcag22_geometry_contrast.npk` (part 3) | Rules `focus-visible`, `focus-not-obscured` (from paint order and clips) and `focus-appearance` (unfocused-vs-focused pixel count `1000 n >= 4000 (w + h) - 3434 r`, the integer form of `4w + 4h - (16 - 4\pi)r`) | `WP-TUI-13`, `WP-TUI-16` | `AT-TUI-15` |
| **`WP-TUI-18`** | D | Per-Frame AT-SPI2 Bitset & Role-Naming Verifier (`PORT-TUI-10`) | `src/a11y_audit/atspi_tree_tabring.npk` (part 1) | Rule `name-role`: `atspi_node_invariants_ok` run on every `pump()` (opt-out only through a waiver that names the node and the reason) | `WP-TUI-06` | `AT-TUI-16` |
| **`WP-TUI-19`** | D | Modal-Aware Finite `Tab` / `Shift+Tab` Focus-Ring Cycle Prover | `src/a11y_audit/atspi_tree_tabring.npk` (part 2), `tests/test_wcag22_and_atspi_auditor.npk` | Rule `keyboard`, at audit points: walks the focus ring, detects dead-end focus traps or unreachable `FOCUSABLE` controls, treats a focus-managing container as one stop, and verifies `Esc` modal pop with focus returned to the opener | `WP-TUI-08`, `WP-TUI-18` | `AT-TUI-16` |
| **`WP-TUI-20`** | E | Lockstep `UiStateMachine` & Deterministic PRNG Action Generator | `src/fuzz_replay/stateful_shrinker.npk` (part 1) | Generates valid pointer, keyboard, resize, DPI, scroll, and clipboard atoms from a `trait:UiModel` implementation and a `setup` function value (section 2.8); xoshiro256** seeded from `--seed`, the seed printed on failure | `WP-TUI-08` | `AT-TUI-17` |
| **`WP-TUI-21`** | E | Paired-Event Trace Shrinker (`PORT-TUI-11`) | `src/fuzz_replay/stateful_shrinker.npk` (part 2) | `ddmin` over atoms with `next_shrunk_pair_count`, so `(MouseDown..MouseUp)` & `(ImeStart..ImeEnd)` pairing holds by construction; failure key, flakiness check, simplification passes, replay budget and `ShrinkIncomplete` (section 2.8). The zero-length underflow class reported as `proptest #671` (unverified id) has its own reproducer test. | `WP-TUI-20` | `AT-TUI-17` |
| **`WP-TUI-22`** | E | Mid-Frame Fault Injector (helper `SIGKILL` / `SIGSTOP`, bus-peer loss) | `src/fuzz_replay/chaos_injector.npk`, `tests/test_stateful_shrink_and_chaos.npk` | `inject_driver_fault` on a process handle supplied by the renderer or by the calling test, at a chosen frame phase (simulated `npkvk_drv` crash or hang); scripted desktop-bus peer loss. No `ENOMEM` or `EINTR` injection (section 2.8). | `WP-TUI-05`, `WP-TUI-21` | `AT-TUI-18` |
| **`WP-TUI-23`** | E | `.npkreplay` Failure Bundle & Reproducer Generator (`PORT-TUI-12`) | `src/fuzz_replay/qoi_lz4_replay_bundle.npk` | The writer, reader and replayer of section 2.7: sections, both version fields, limits checked before allocation, LZ4-framed QOI frames (`npkimg` + `npkcompress`, no video container), the `REPR` stand-alone `.npk` regression test, the access snapshot at the failing step | `WP-TUI-14`, `WP-TUI-21` | `AT-TUI-18`, `AT-TUI-20`, `AT-TUI-24` |
| **`WP-TUI-24`** | E | Injection-Safe Markdown Report & `AF_UNIX`-Only Watch Stream | `src/fuzz_replay/report_watch_stream.npk` | Escapes every widget label and access string for Markdown and removes control characters; writes the report and its PNGs through the confined store; forbids LAN HTTP/WS listeners (the `CVE-2026-114126`/`114125` class); the watch stream offers no operation that accepts goldens | `WP-TUI-23` | `AT-TUI-19` |
| **`WP-TUI-25`** | F | Parallel `npktest-ui` CLI Runner, Shard Balancer & JUnit/JSON Summary | `src/bin/npktest_ui_cli.npk` | `tui_main` and the runner of section 2.9: explicit `TestEntry` table, hash sharding, worker processes with crash recovery and a real-time watchdog, merged deterministic reports, `goldens accept` and `goldens orphans` (`--update-goldens` refused under `CI`, `--wcag=aa\|aaa`, `--backend=fb\|lavapipe\|dual`, `--seed=HEX`, `--jobs`, `--shard`) | `WP-TUI-01..24` | `AT-TUI-20`, `AT-TUI-22`, `AT-TUI-25` |
| **`WP-TUI-26`** | F | NIKOS & `npkprove` Formal Soundness Gate Across All 12 Ports | `scripts/verify_nikos_all.sh` | `SROA -> ikos-pp -> ikos-analyzer` `0` errors / `0` warnings across perceptual math, WCAG geometry, AT-SPI2 & shrinker | `WP-TUI-25` | `AT-TUI-21` |
| **`WP-TUI-27`** | F | Cross-Distro Determinism & `64 MiB` `/dev/shm` Container Stress Suite | `tests/test_lavapipe_and_64m_shm_ci.npk`, `roadmap/PERF-BASELINE.md` | Proves bit-identical `npkrender-fb` hashes across `-O0`/`-O2` and `0` `SIGBUS` under `mount -o size=64M /dev/shm`; records the reference machine and the baselines of the timed gates | `WP-TUI-26` | `AT-TUI-03`, `AT-TUI-05`, `AT-TUI-22` |
| **`WP-TUI-28`** | F | Release Packaging, Authoring Guide & `run_headless_selftest_ci.sh` | `README.md`, `roadmap/MILESTONES.md`, `scripts/run_headless_selftest_ci.sh` | Complete `README.md`, `roadmap/MILESTONES.md`, and 1-command headless Linux CI gate | `WP-TUI-27` | `AT-TUI-22` |

## 5. Verbatim Live-Verified Phase-0 Seed (`src/seed/npktest_ui_seed.npk`)

Compiled directly on **2026-12-27** with live `npkc --extra-picky=no-wildx` (`3f8b455` and `2ab8d2c`, static zero-libc Linux ELF `-O0` exit `0` == `-O2` exit `0`) and is NIKOS-clean (`opt -passes=sroa -> ikos-pp -opt=basic -> ikos-analyzer`: **`656` checks: `536` ok, `120` unreachable, `0` errors, `0` warnings**). This covers the calls the harness makes with fixed arguments, not every input, and NIKOS does not model Nitpick traps such as `IntOverflow`; discharge `npkc --obligations` for those.

```nitpick
// Phase-0 Executable Seed & NIKOS Formal Soundness Harness for npktest-ui (shaglama/npktest-ui, Linux-only).
mod:npktest_ui_seed;

// Bit positions are `AtspiStateType` in at-spi2-core `atspi/atspi-constants.h`; all of these sit in word 0 of the 2-word state array.
pub fixed uint32:ATSPI_BIT_INVALID    = 1u32;       // (1 << 0)  ATSPI_STATE_INVALID
pub fixed uint32:ATSPI_BIT_ACTIVE     = 2u32;       // (1 << 1)  ATSPI_STATE_ACTIVE
pub fixed uint32:ATSPI_BIT_DEFUNCT    = 64u32;      // (1 << 6)  ATSPI_STATE_DEFUNCT
pub fixed uint32:ATSPI_BIT_ENABLED    = 256u32;     // (1 << 8)  ATSPI_STATE_ENABLED
pub fixed uint32:ATSPI_BIT_FOCUSABLE  = 2048u32;    // (1 << 11) ATSPI_STATE_FOCUSABLE
pub fixed uint32:ATSPI_BIT_FOCUSED    = 4096u32;    // (1 << 12) ATSPI_STATE_FOCUSED
pub fixed uint32:ATSPI_BIT_SELECTABLE = 4194304u32; // (1 << 22) ATSPI_STATE_SELECTABLE

// 1. Integer-Scaled Kotsarenko & Ramos (2010) / pixelmatch YIQ NTSC Perceptual Color Delta.
// Computes scaled perceptual squared distance for sRGB bytes in [0, 255] with zero floats!
pub func:yiq_perceptual_delta_scaled = int64(uint8:r1, uint8:g1, uint8:b1, uint8:r2, uint8:g2, uint8:b2) pure never fails {
    int64:dr = (r1 => int64) - (r2 => int64);
    int64:dg = (g1 => int64) - (g2 => int64);
    int64:db = (b1 => int64) - (b2 => int64);

    // pixelmatch 7.2.0's matrix scaled by 10^6 (max |y_k| <= 255,000,000, so each square stays below 6.6e16)
    int64:yk = (dr * 298895i64) + (dg * 586622i64) + (db * 114482i64);
    int64:ik = (dr * 595978i64) - (dg * 274176i64) - (db * 321802i64);
    int64:qk = (dr * 211470i64) - (dg * 522617i64) + (db * 311147i64);

    int64:y2 = (yk * yk) / 1000000i64;
    int64:i2 = (ik * ik) / 1000000i64;
    int64:q2 = (qk * qk) / 1000000i64;

    // Weights 0.5053, 0.2990, 0.1957 scaled by 10^4; the rounded division returns pixelmatch's float64 value to within 1 (max ~35,215)
    pass (((y2 * 5053i64) + (i2 * 2990i64) + (q2 * 1957i64) + 5000000000i64) / 10000000000i64);
};

// 2. WCAG 2.2 Level AA SC 2.5.8 Target Size (Minimum): >= 24x24 logical px, OR the spacing exception: a 24px-diameter circle
// centred on the undersized target must not intersect another target, nor the same circle of another undersized target.
// Sizes and centre deltas are physical pixels for ONE neighbour (call once per nearby target); with no neighbour, skip the call.
// `dpi_scale_q8` is HiDPI scale in Q8 (`256` == 1.0x, `384` == 1.5x, `512` == 2.0x).
pub func:clamp_px_q0 = int64(int64:v) pure never fails {
    int64:a = is (v < (0i64 - 65536i64)) : 65536i64 : (is (v < 0i64) : (0i64 - v) : v);
    pass (is (a > 65536i64) : 65536i64 : a);
};

pub func:wcag22_sc258_target_ok = bool(int64:w_px, int64:h_px, int64:center_dx_px, int64:center_dy_px, int64:nb_w_px, int64:nb_h_px, int64:dpi_scale_q8) pure never fails {
    if ((w_px <= 0i64) || (h_px <= 0i64) || (nb_w_px <= 0i64) || (nb_h_px <= 0i64)) { pass false; }
    int64:w = raw clamp_px_q0(w_px);
    int64:h = raw clamp_px_q0(h_px);
    int64:nw = raw clamp_px_q0(nb_w_px);
    int64:nh = raw clamp_px_q0(nb_h_px);
    int64:dx = raw clamp_px_q0(center_dx_px);
    int64:dy = raw clamp_px_q0(center_dy_px);
    int64:sc = is (dpi_scale_q8 < 128i64) : 128i64 : (is (dpi_scale_q8 > 1024i64) : 1024i64 : dpi_scale_q8);
    int64:min_edge_q8 = 24i64 * sc;
    if (((w * 256i64) >= min_edge_q8) && ((h * 256i64) >= min_edge_q8)) {
        pass true;
    }
    int64:req_sq_q16 = min_edge_q8 * min_edge_q8;
    // Circle vs neighbour rectangle, in doubled pixels so half-sizes stay integral: 2 * radius == 24 logical px.
    int64:gx2_raw = (2i64 * dx) - nw;
    int64:gy2_raw = (2i64 * dy) - nh;
    int64:gx2 = is (gx2_raw < 0i64) : 0i64 : gx2_raw;
    int64:gy2 = is (gy2_raw < 0i64) : 0i64 : gy2_raw;
    if ((((gx2 * gx2) + (gy2 * gy2)) * 65536i64) < req_sq_q16) { pass false; }
    // An undersized neighbour has a 24px circle of its own: centres must be at least two radii (24 logical px) apart.
    if (((nw * 256i64) < min_edge_q8) || ((nh * 256i64) < min_edge_q8)) {
        pass ((((dx * dx) + (dy * dy)) * 65536i64) >= req_sq_q16);
    }
    pass true;
};

// 3. Linux AT-SPI2 (`org.a11y.atspi.Cache`) Per-Frame Accessibility Node Auditor.
pub func:atspi_node_invariants_ok = bool(uint32:state_bits, bool:is_interactive, int64:name_bytes) pure never fails {
    // Live nodes must never expose INVALID or DEFUNCT
    if ((state_bits & (ATSPI_BIT_INVALID | ATSPI_BIT_DEFUNCT)) != 0u32) { pass false; }
    // FOCUSED implies FOCUSABLE
    if (((state_bits & ATSPI_BIT_FOCUSED) != 0u32) && ((state_bits & ATSPI_BIT_FOCUSABLE) == 0u32)) { pass false; }
    // Per at-spi2-core spec: ACTIVE must NOT be set on FOCUSABLE or SELECTABLE widgets!
    if (((state_bits & ATSPI_BIT_ACTIVE) != 0u32) && ((state_bits & (ATSPI_BIT_FOCUSABLE | ATSPI_BIT_SELECTABLE)) != 0u32)) { pass false; }
    // Interactive controls must expose a non-empty accessible Name
    if (is_interactive && (name_bytes < 1i64)) { pass false; }
    pass true;
};

pub func:nikos_proof_harness = int32() never fails {
    // 1. Identical pixels -> 0; 1-LSB rounding -> <= 2; Cyan (0,255,255) vs Red (255,0,0) -> max ~35,215 (> 352 threshold@0.1)
    if ((raw yiq_perceptual_delta_scaled(40u8, 120u8, 200u8, 40u8, 120u8, 200u8)) != 0i64) { pass 1i32; }
    if ((raw yiq_perceptual_delta_scaled(128u8, 128u8, 128u8, 128u8, 129u8, 128u8)) > 2i64) { pass 2i32; }
    if ((raw yiq_perceptual_delta_scaled(0u8, 255u8, 255u8, 255u8, 0u8, 0u8)) < 35000i64) { pass 3i32; }
    // Blue vs near-yellow: float64 gives 32410.3
    int64:by = raw yiq_perceptual_delta_scaled(0u8, 0u8, 255u8, 254u8, 255u8, 0u8);
    if ((by < 32409i64) || (by > 32411i64)) { pass 14i32; }

    // 2. WCAG 2.2 SC 2.5.8: 20x20 button @ 1.0x (256) with 4px gap (center dx=24) PASSES; with 0px gap (dx=20) FAILS!
    if (!(raw wcag22_sc258_target_ok(20i64, 20i64, 24i64, 0i64, 20i64, 20i64, 256i64))) { pass 4i32; }
    if (raw wcag22_sc258_target_ok(20i64, 20i64, 20i64, 0i64, 20i64, 20i64, 256i64)) { pass 5i32; }
    // A wide neighbour 1px away fails although its centre is 61px off (2px away is exactly tangent and passes); huge arguments answer instead of overflowing
    if (raw wcag22_sc258_target_ok(20i64, 20i64, 61i64, 0i64, 100i64, 40i64, 256i64)) { pass 9i32; }
    if (!(raw wcag22_sc258_target_ok(20i64, 20i64, 62i64, 0i64, 100i64, 40i64, 256i64))) { pass 13i32; }
    if (!(raw wcag22_sc258_target_ok(9223372036854775807i64, 9223372036854775807i64, 0i64 - 9223372036854775807i64, 0i64, 20i64, 20i64, 256i64))) { pass 10i32; }

    // 3. AT-SPI2: ENABLED|FOCUSABLE|FOCUSED (256|2048|4096 = 6400u32) named button passes; unnamed or FOCUSED-without-FOCUSABLE fails
    if (!(raw atspi_node_invariants_ok(6400u32, true, 12i64))) { pass 6i32; }
    if (raw atspi_node_invariants_ok(6400u32, true, 0i64)) { pass 7i32; }
    if (raw atspi_node_invariants_ok(4096u32, true, 12i64)) { pass 8i32; }
    // DEFUNCT (1 << 6) and ACTIVE-on-FOCUSABLE (2|2048) both fail
    if (raw atspi_node_invariants_ok(6464u32, true, 12i64)) { pass 11i32; }
    if (raw atspi_node_invariants_ok(2050u32, true, 12i64)) { pass 12i32; }

    pass 0i32;
};

func:main = int32(cstring[]:argv) {
    if (argv.len < 0i64) { exit 2i32; }
    exit (raw nikos_proof_harness());
};

// Exit codes: nitpick-libs/PLAYBOOK.md section 3 (DriverLeak = 103 is this stack's own; the PLAYBOOK assigns none).
func:failsafe = int32(Error:e) {
    pick (e) {
        (OutOfBounds)       { exit 94i32; },
        (IntOverflow)       { exit 93i32; },
        (DivByZero)         { exit 97i32; },
        (DivOverflow)       { exit 98i32; },
        (ShiftRange)        { exit 115i32; },
        (LimitViolated)     { exit 109i32; },
        (DecreasesViolated) { exit 108i32; },
        (HeapOom)           { exit 92i32; },
        (HeapBadRequest)    { exit 91i32; },
        (StackExhausted)    { exit 106i32; },
        (MachineFault)      { exit 107i32; },
        (Unreachable)       { exit 95i32; },
        (WildLeak)          { exit 96i32; },
        (DriverLeak)        { exit 103i32; },
        (*)                 { exit 99i32; }
    }
    exit 9i32;
};
```

## 6. 25 Measurable Acceptance Gates (`AT-TUI-01..25`)

How the gates run. A time holds at `-O2` on the reference machine recorded in `roadmap/PERF-BASELINE.md` (written by `WP-TUI-27`) and is also stored there as a ratio to a baseline run of the same binary; CI on other hardware fails on a regression of more than `25%` against its own baseline. A gate that needs `lavapipe` or a container prints `SKIPPED: <what>` where that is missing; a skip is listed in `roadmap/MILESTONES.md` and is not a pass. Random tests print their seed. Gates about `TerminalAnvil`, `DocViewAnvil` and `VideoViewAnvil` are gates of the repositories that own those widgets and of the F4 bridge, run with this harness.

1. **`AT-TUI-01` (Strict Picky & Zero-C Compilation)**: `100%` of `src/` and `tests/` compile under `npkc --extra-picky=no-wildx` with `0` in-process C libraries and `0` `DEF-235` banned identifiers. A search shows that no file imports `npkvideo`, `npkdocview`, `npkterm` or `npkaudio`, and that the pixel core of section 2.3 imports nothing but `npkimg`.
2. **`AT-TUI-02` (`FakeAsync` Zero-`sleep()` Determinism & Perpetual-Ticker Safety)**: Running a `1,000`-step animation + cursor-blink scenario `100` times produces bit-identical frame timestamps and frame hashes; `pump_and_settle_bounded()` returns on blinking cursors and indeterminate spinners, and on a repeating timer that is not tagged perpetual it fails `ETuiSettleTimeout` naming that timer.
3. **`AT-TUI-03` (Zero-Host-Fontconfig Cross-Distro Bit-Exactness)**: `HeadlessFbHost` produces identical `Bgra8Premul` buffer hashes regardless of `/etc/fonts` contents (including when `/etc/fonts` and `/usr/share/fonts` are absent and `HOME` is unset); a font file whose bytes differ from `MANIFEST.tsv` fails `ETuiFontSetMismatch` before any frame.
4. **`AT-TUI-04` (WSI-Free Mesa `lavapipe` Offscreen Vulkan Execution)**: `HeadlessLavapipeVkHost` pins `VK_ICD_FILENAMES` / `VK_DRIVER_FILES`, disables implicit layers, and renders + reads back `npkrender-gpu` frames through `RenderBackend::readback_bgra8` with `DISPLAY` and `WAYLAND_DISPLAY` unset and **without** `VK_EXT_headless_surface`. Skipped with `SKIPPED: lavapipe` where no `lavapipe` ICD manifest is installed.
5. **`AT-TUI-05` (Docker `64 MiB` `/dev/shm` `SIGBUS` Immunity)**: Dual-backend `3840x2160` 4K tests complete inside a container with `/dev/shm` capped at `64 MiB` (`0` `SIGBUS` exit `135`), and the used size of `/dev/shm` is the same before and after the run. Where the container cannot be made, the second check still runs and the first is skipped.
6. **`AT-TUI-06` (Semantic Locator Fidelity)**: `by_role_name` and `by_label` resolve targets from a `5,000`-node access snapshot and return a structured error listing every candidate when two nodes share an identical role+name; one lookup takes `< 50 us` on the reference machine.
7. **`AT-TUI-07` (Fractional HiDPI Input & Hit-Test Parity)**: Synthetic clicks, drags, and scroll gestures hit identical logical widget targets across `1.0x`, `1.25x`, `1.5x`, and `2.0x` DPI scales.
8. **`AT-TUI-08` (IME Preedit & Keyboard Chord Coverage)**: Multi-stage CJK preedit composition (`update -> commit` and `update -> cancel`), modifier chords, key repeat on virtual time and a clipboard paste drive `CodeEditorAnvil` through the `PlatformEvent` values a display host would deliver, and the editor's resulting text, caret and selection equal the expected values. Kitty `CSI u` encoding is a gate of `npkterm`.
9. **`AT-TUI-09` (`< 2.0 ms` `1920x1080` Tile-Hashed Perceptual Diff Latency)**: Comparing two `1920x1080` frames with `5%` modified tiles evaluates the per-pixel metric only inside the modified tiles (checked by a counter) and completes in **`< 2.0 ms`** (`-O2`) on one core of the reference machine, of which the cull of the unchanged tiles takes `< 0.25 ms`.
10. **`AT-TUI-10` (YIQ Perceptual Accuracy)**: `yiq_perceptual_delta_scaled` matches a `flt64` evaluation of the Kotsarenko & Ramos formula within `<= 1` unit across `100,000` seeded RGB pairs and all pairs of cube corners (`(0,255,255)` vs `(255,0,0)` = `35,214..35,215`). The OKLab/HyAB metric is deferred and has no gate.
11. **`AT-TUI-11` (Vyšniauskas `3x3` AA Separation vs `1px` Shift Detection)**: On the calibration corpus of section 2.5, every correct cross-backend pair (`npkrender-gpu` Slug vs `npkrender-fb` `4xN`) passes `CrossBackend`, and every seeded defect fails: a `1 px` shifted button border, a missing `6x6` status dot (`max_window_failures`), coverage wrong by one step in eight, and sRGB treated as linear (tile mean). The corpus frames are committed with the Mesa version that produced them, so the gate runs without `lavapipe`; with `lavapipe` present the pairs are also rendered live.
12. **`AT-TUI-12` (3-Panel Diagnostic Heatmap Output)**: Every visual mismatch writes an `npkimg` PNG displaying Expected, Actual, and color-coded diff (`Yellow = ignored AA`, `Crimson = failed perceptual delta`).
13. **`AT-TUI-13` (W3C May-2021 `0.04045` Contrast Precision)**: `audit_contrast_srgb` flags a `4.48:1` normal-text foreground/background pair and passes `4.51:1`. For all `65,536` grey-on-grey pairs and `100,000` seeded colour pairs its decision at `3:1`, `4.5:1` and `7:1` equals a `flt64` evaluation of the W3C formula, except where that ratio is within `0.005` of the threshold. Text of `24` px, and bold text of `19` px, is classed large; `18` px bold is not.
14. **`AT-TUI-14` (WCAG 2.2 SC 2.5.8 Target Size & Circle Spacing Proof)**: `20x20` buttons separated by `4 px` (`center_dx = 24`) pass Level AA; `20x20` buttons touching (`center_dx = 20`) fail, and so does a `20x20` button `1 px` from a `100x40` neighbor (`center_dx = 61`), with `A11yViolation::TargetSizeSc258`.
15. **`AT-TUI-15` (WCAG 2.2 SC 2.4.7, 2.4.11/2.4.12 Occlusion & SC 2.4.13 `2px`-Perimeter Proof)**: A control whose focused and unfocused frames are identical fails `focus-visible`. Focusing an input wholly covered by a sticky footer fails `SC 2.4.11` (AA), and one half covered passes AA and fails `SC 2.4.12` (AAA). In AAA mode, a `2px` focus ring *inset away from* the control's outer edge fails `SC 2.4.13` perimeter area while a `2px` `>= 3:1` ring outset from or flush with that edge passes.
16. **`AT-TUI-16` (Per-Frame AT-SPI2 State & Finite Tab-Ring Gate)**: Unnamed interactive buttons, `FOCUSED`-without-`FOCUSABLE` nodes and `ACTIVE`-on-`FOCUSABLE` nodes fail `pump()` immediately; an involuntary `Tab` trap, a focusable control the ring never reaches, and a modal that `Esc` does not close each fail the next audit point. A waiver without a reason is refused.
17. **`AT-TUI-17` (Paired-Event Shrinking, Termination & Zero-Underflow Proof)**: A `250`-atom failing random UI trace shrinks within `2,000` replays to a `<= 5`-atom reproducer without orphaning `MouseDown`/`MouseUp` or IME pairs. Failing traces of `0` and `1` atoms are returned unchanged with no negative or wrapped length (the class reported as `proptest #671`, unverified id). A trace that fails two times in three is reported `Flaky` and is not shrunk. A different failure met while shrinking is recorded and not followed. With the budget set to `10` replays the result is marked `ShrinkIncomplete`.
18. **`AT-TUI-18` (Mid-Frame `EDriverFault` GPU Chaos Survival)**: Killing the Vulkan helper (`SIGKILL`) and stopping it (`SIGSTOP`) at each frame phase during an active drag in an `npkgui` scene: the next `pump()` returns a framebuffer-backend frame whose hash equals the framebuffer-only run's frame for that step, and no input event is lost. Skipped without `lavapipe`.
19. **`AT-TUI-19` (`CVE-2026-114126` / `114125` Server Exposure, Archive & Report Hardening)**: Golden archives containing `../` or a symlink in any path component reject via `openat2`, watch mode binds strictly to `0600` `AF_UNIX` (`0` TCP/WS ports), and malicious widget labels (`<script>`, `](javascript:...)`) are inertly escaped in reports.
20. **`AT-TUI-20` (Deterministic `.npkreplay` Round-Trip)**: Every failed run emits a `.npkreplay` that reproduces the same failure key at the same step with the same frame hashes on replay. A committed bundle of format version `1`, schema `1` is replayed in CI, so a later schema change must keep it readable. Replaying against a build that renders differently reports `ReplayDiverged` with the first differing frame.
21. **`AT-TUI-21` (NIKOS Formal Verification Gate)**: `ikos-analyzer` reports **`0` errors and `0` warnings (`SAFE`)** across `npktest_ui_seed.npk` (`656` checks) and all pure perceptual, WCAG, AT-SPI2, and shrinker modules.
22. **`AT-TUI-22` (Headless Linux Container Self-Test CI)**: `scripts/run_headless_selftest_ci.sh` executes in an isolated container with no GPU and no X11/Wayland sockets; with `--deterministic-report` its output is byte-identical for `--jobs=1` and `--jobs=4`; on the reference machine it takes `< 35` seconds.
23. **`AT-TUI-23` (Time Sources & Pump Order)**: `scripts/check_time_sources.sh` finds no clock read under `src/` outside `src/bin/npktest_ui_cli.npk`. Two timers with one deadline fire in `TimerId` order; input queued for a time is delivered after that time's timers and before its frame; `pump_us` with a negative value, or past `max_virtual_us`, fails `ETuiClockRange` and leaves `now_us` unchanged; a task that reschedules itself without end fails `ETuiTaskRunaway`; one hour of virtual time over an idle window with a blinking cursor renders only the frames in which the cursor changes.
24. **`AT-TUI-24` (`.npkreplay` Versions & Hostile Input)**: `open_npkreplay_bundle` on `100,000` seeded mutations of valid bundles, and on a small bundle cut at every byte, never traps and returns a valid bundle or a typed error. A section declaring more than the raw-length limit, an LZ4 frame that would expand past its declared length, a wrong checksum, an unknown `format_version` and a newer `event_schema_version` are each refused with their own error before any large allocation; an unknown section tag is skipped; a bundle that would exceed `max_bundle_bytes` is written with `frames_truncated` set.
25. **`AT-TUI-25` (Golden Workflow & Runner Isolation)**: A mismatching golden writes only under `goldens/.pending/`; `--update-goldens` with `CI` set exits `2` and writes nothing; `goldens accept` moves the image and changes one manifest line; `goldens orphans` lists an unreferenced entry; the same pixels encode to the same PNG bytes. A suite holding one trapping test and one test in an endless loop reports them `Crashed` and `TimedOut` and still runs every other test. `--shard=0/3`, `1/3` and `2/3` together run each test exactly once.

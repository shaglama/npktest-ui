# npktest-ui

[![CI](https://github.com/shaglama/npktest-ui/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shaglama/npktest-ui/actions/workflows/ci.yml)

Tests for the windows of [npkgui](https://github.com/shaglama/npkgui), in [Nitpick](https://github.com/alternative-intelligence-cp/nitpick): without a screen, without waiting, and with the same result on every machine. A test finds
a button by the name that a screen reader would say, clicks on it, moves the clock itself, and compares what it sees with a golden picture. Without a C library.

- **Time belongs to the test.** Nothing here sleeps or reads a clock: whatever a program waits for comes when the test lets time pass, in the same order each time. An hour with a blinking caret is over in a moment.
- **What a person can do.** The pointer goes through whole pixels of the screen and into what is in front; what is covered, switched off or somewhere else can't be clicked. Keys, touch, wheels, input methods, the clipboard, files that
  are dropped, and dialogs of the desktop that somebody answers.
- **Everybody can use it.** Rules of WCAG 2.2 are looked at in each frame, and an audit goes round with the Tab key, reads every text against what is behind it, and looks for a focus that one can't see.
- **Random use.** `fuzz` does hundreds of things that somebody could do. When something breaks it finds the shortest way there, and writes it down as steps that one can read and run again.
- **Golden pictures that mean something.** They are drawn by the processor in whole numbers, so they are compared to the byte, and only a person can accept another one. What is different is shown as an eye would see it.
- **Both renderers.** With Mesa's lavapipe the GPU's renderer draws each frame as well, without a graphics card, and has to agree. Its driver can be killed in the middle of a test.
- **A failure is a file.** An `.npkreplay` has all steps, the sum of each frame and the last pictures. It plays again on another machine, to the same frame.

## A test

Check out this repository next to npkgui and the repositories that [npkgui needs](https://github.com/shaglama/npkgui#readme), and import its one public file by a relative path. A suite is a program: it has names of tests, and runs the one that it is asked for.

```nitpick
use "../../npkgui/src/api/npkgui_api.npk".*;
use "../src/api/npktest_ui_api.npk".*;

struct:CounterTests = { int64:none; };
impl:CounterTests:Suite = {
    func:name = string(CounterTests->:self) never fails { pass "counter"; };
    func:tests = string(CounterTests->:self) never fails { pass "counts\nas a scenario\neverybody can use it\nrandom use"; };
    async func:run = NIL(CounterTests->:self, Tester->:t, string:test) {
        Counter:c = Counter{ n: 0i64 };
        drop begin(t, @c);
        if (raw is_test(test, "counts")) {
            relay expect_usable(t, raw by_role(Role.Button, "From the beginning"), false);
            relay click(t, @c, raw by_role(Role.Button, "One more"));
            relay press(t, @c, "Space");                                    // the button has the keyboard now
            relay expect_there(t, raw by_role(Role.Heading, "2"));
            relay (await settle(t, @c));                                    // until nothing moves any more
        }
        if (raw is_test(test, "as a scenario")) {
            relay (await run_scenario(t, @c, "click button \"One more\"\nexpect heading \"1\"\nkey Tab\nkey Enter\nexpect heading \"0\"\nexpect unusable button \"From the beginning\""));
        }
        if (raw is_test(test, "everybody can use it")) { relay (await audit(t, @c)); }
        if (raw is_test(test, "random use")) { relay (await fuzz(t, @c, 500i64)); }
        pass NIL;
    };
};
async func:main = int32(cstring[]:args) {
    CounterTests:tests = CounterTests{ none: 0i64 };
    Result<int32>:code = await run_suite(@tests, args);
    if (code.is_error) { exit 1i32; }
    exit code.value;
};
```

`Counter` is a `Program` of npkgui, the same one that `run_app` shows in a window. [examples/counter_test.npk](examples/counter_test.npk) has all of it:

```sh
scripts/build.sh -o build examples/counter_test.npk
build/counter_test.O2
```

| | |
| :--- | :--- |
| Finding | `by_role`, `by_name`, `by_text` for a part, `by_value`, `by_key`, `the_only`, `the_nth`, `inside`. When more than one thing fits, the test fails and names them all |
| Doing | `click`, `double_click`, `click_right`, `tap`, `hover`, `drag_onto`, `drag_by`, `wheel_over`, `focus_on`, `bring_into_view`, `hold_mods` for clicks with Ctrl or Shift; `press`, `hold_key`, `type_in`, `compose`, `commit`; `resize`, `set_scale`, `set_theme`, `window_focus` |
| The desktop | `fill_clipboard`, `paste_bytes`, `drop_files`, `expect_asked` and `answer` for its dialogs, `ask_to_close` |
| Time | `pump` to the next frame, `pump_us`, `settle`, `hand_later` for what comes while time passes, `let_work` for what the program has its threads do |
| Expecting | `expect_there`, `expect_seen`, `expect_gone`, `expect_count`, `expect_value`, `expect_number`, `expect_state`, `expect_usable`, `expect_focused`, `expect_title`, `expect_clipboard`, and `expect` for anything else |
| Looking | `expect_picture`, `audit`, `waive` for an exception to a rule, with its reason |
| Searching | `fuzz`, with what the program's `Model` says in `check`; `inject_fault` for the driver of the GPU |

What a test chooses is in `t.config`: the size of the window, its scale and theme, how often there is a frame, which rules count.

## Scenarios

A scenario says the same as text. Who can't read the program can read it, and it can come from a file:

```
click button "Save"
type Hello
key Ctrl+S
expect status "Saved"
expect no dialog
```

`WORDS` has every line that there can be. What `fuzz` has found is written down in this way, too.

## Running a suite

Each test has a process of its own, several run at the same time, and one that crashes or never ends is only that.

```sh
counter_test.O2                                 # everything, as many at a time as the machine has processors
counter_test.O2 --filter='random*' --seed=2a    # some of it, with other random numbers
counter_test.O2 --shard=0/3 --junit=out.xml     # a third of it, for one of three machines
counter_test.O2 --backend=both --wcag=aaa       # both renderers, and the stricter rules
```

It ends with 0 when all is well, with 1 when something has failed, with 2 when it doesn't understand what it is asked for, and with 3 when something was left out although `--no-skips` was given. `--help` has the rest.

Of a test that fails, `test-results/` has a report in Markdown, a picture, and an `.npkreplay`. What is in that one says the program `npktest-ui`, which `scripts/build.sh -o build src/bin/npktest_ui_cli.npk` makes, without the program that was tested:

```sh
npktest-ui show test-results/counter.counts.npkreplay --pictures=folder
```

## Golden pictures

`expect_picture(t, "name")` compares the last frame with `goldens/SUITE/TEST/name@SCALE-THEME.png`. One that is missing or different fails the test, and what the window looks like now waits in `goldens/.pending/`, next to a picture of the differences.
A person looks at it, and then:

```sh
npktest-ui goldens pending              # what waits
npktest-ui goldens accept 'counter/*'   # takes its place, and its line in goldens/MANIFEST.tsv
npktest-ui goldens check                # whether all of them are what the list says
```

Running a suite with `--update-goldens` does both at once, and is refused where `CI` is set. `--orphans` names pictures that no test asks for any more.

## The rules

| Rule | WCAG 2.2 | What is looked at |
| :--- | :--- | :--- |
| `name-role` | 4.1.2 | Whatever can be used has a role and a name. In each frame |
| `target-size` | 2.5.8, 2.5.5 | A target has 24 x 24 pixels, or enough room around it; 44 x 44 for AAA. In each frame |
| `contrast-text` | 1.4.3, 1.4.6 | Each text against what is really behind it: 4.5:1, or 3:1 when it is large; 7:1 and 4.5:1 for AAA |
| `contrast-nontext` | 1.4.11 | The edge of a control against what is around it: 3:1. Only a warning |
| `keyboard` | 2.1.1, 2.1.2 | Tab reaches everything and is never caught, Shift+Tab goes the same way back, Escape closes a dialog |
| `focus-visible` | 2.4.7 | The thing with the keyboard looks different |
| `focus-not-obscured` | 2.4.11, 2.4.12 | And isn't covered: not all of it, or for AAA nothing |
| `focus-appearance` | 2.4.13 | The ring is large enough and strong enough. AAA |

The first two count in each frame, `contrast-text` whenever a test calls `settle`, and all of them in `audit`. To keep these rules isn't to conform to WCAG: whether a name says the right thing, and much else, only a person can tell.

## What to know before relying on it

- **A frame is a function of the test.** Only fonts that come with npkgui are used, and those that a test adds with `add_fonts`, whose sums are checked. The fonts, settings and language of the machine make no difference.
- **Without lavapipe** tests that need it say `SKIPPED`, and that isn't passing: `--no-skips` makes it trouble. They need `npkvk_drv` of [npkvulkan](https://github.com/shaglama/npkvulkan), too, beside the suite or where `NPKGUI_DRIVER` says.
- **Threads of a program** don't run in a test. What they are asked to do is done one after the other when the test says so, so that one can also look at a window that still waits. `settle` does that by itself.
- **Your own sources** shouldn't read a clock: `scripts/check_time_sources.sh src` finds those that do.
- **To look on** while a suite runs: `--here --watch=SOCKET`, and `npktest-ui watch SOCKET --pictures=folder`. The socket belongs to the user alone, and nothing that a viewer says is read.

## How it is tested

With itself: [tests/house.npk](tests/house.npk) is a suite of this library about this library. It runs at `-O2`, and at `-O0` in a room without fonts, network, home or display and with 64 MiB of `/dev/shm`, and both have to say the same to the byte.

| | |
| :--- | :--- |
| Time | A thousand frames with a caret, a bar that goes round and a box that moves, a hundred times over: the same pixels at the same moments |
| The toolkit | Every page of npkgui's gallery keeps the rules in all three themes, and 4,800 random deeds find nothing wrong |
| Pictures | Every pair of colours next to floating point, and every mark next to [pixelmatch](https://github.com/mapbox/pixelmatch) 7.2.0 |
| Both renderers | Right pictures of both pass, and each of them with a border a pixel off or a missing dot fails |
| Failures | A trace of 250 deeds becomes one of five at most. One that fails only sometimes is called that |
| The GPU | Its driver is killed and stopped at every point of a frame: the next picture is the one that the processor draws |
| Files | 100,000 damaged `.npkreplay` files, and a small one cut off at each byte: each is read or refused |
| The runner | Tests that crash, never end, end too early or say far too much; the same report for one job and for eight |
| Proofs | NIKOS: comparing pictures, contrast, targets, patterns, and numbers of files do no undefined operation and read nothing outside, whatever they get |

[MILESTONES.md](roadmap/MILESTONES.md) has the numbers for each gate.

```sh
python3 tests/assets.py                 # pixelmatch, into ~/.cache/npktest-ui
python3 tests/suite.py --references     # numpy, Pillow and xxhash
scripts/ci.sh                           # every gate
```

It needs Linux on x86-64, LLVM 20.1.8, a C compiler, Node.js, Python 3.14, and the repositories of the npkgui stack next to this one. The proofs need NIKOS; without it `NPKTEST_UI_ALLOW_NO_NIKOS=1` leaves them out.

| | |
| :--- | :--- |
| `src/api` | The file to import |
| `src/harness` | The window under test: its clock, its steps, its threads, and what draws it |
| `src/locators` | Finding things, doing something with them, and scenarios |
| `src/a11y_audit` | The rules of accessibility |
| `src/perceptual` | Comparing pictures, and the golden ones |
| `src/fuzz_replay` | Random use, shorter traces, `.npkreplay`, reports, and who looks on |
| `src/runner`, `src/bin` | The command line of a suite, and the program `npktest-ui` |
| `src/store`, `src/contracts` | Files that stay in their folder, and what all of them share |
| `assets/fonts` | Arabic, Hebrew, Chinese, Korean and emoji for tests, each a part of a font with its licence |
| [Blueprint](research/NPKTEST-UI-MASTER-BLUEPRINT.md) | The design, the interfaces that others rely on, the work packages and their acceptance tests |
| [Milestones](roadmap/MILESTONES.md) | Where it stands, and what was measured |

## License

Apache-2.0. See [LICENSE](LICENSE).

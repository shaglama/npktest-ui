# npktest-ui

A test library for user interfaces for the [npkgui](https://github.com/shaglama/npkgui) stack, in [Nitpick](https://github.com/alternative-intelligence-cp/nitpick), without C libraries. It will run user interfaces without a screen and without waiting: tests control the time, find widgets by role and name, and compare pictures.

**Planned.** Nothing here can be used yet. The [execution order](https://github.com/shaglama/npkgui/blob/main/roadmap/EXECUTION-ORDER.md) shows what comes before it.

## What it will do

- A clock that only moves when the test says so.
- Queries by accessible role and name, and input as a user would give it.
- Golden pictures with a tolerance for what eyes can't see.
- Accessibility checks, and random sequences of actions that look for crashes and broken rules.

[npkgui](https://github.com/shaglama/npkgui), [npkterm](https://github.com/shaglama/npkterm), [npkdocview](https://github.com/shaglama/npkdocview) and [npkforge](https://github.com/shaglama/npkforge) are tested with it.

## What's here

| | |
|---|---|
| [Blueprint](research/NPKTEST-UI-MASTER-BLUEPRINT.md) | The design, the interfaces that others rely on, the work packages and their acceptance tests |
| [Phase 0](roadmap/PHASE0-CHECKLIST.md) | Where to begin |
| `src/seed` | Small programs that pin down the riskiest arithmetic of the plan |

`scripts/verify_seed.sh` builds the seed with `npkc`, runs it at `-O0` and `-O2`, and has NIKOS check it where that is installed. It
needs Linux on x86-64 and LLVM 20.1.8.

## License

Apache-2.0. See [LICENSE](LICENSE).

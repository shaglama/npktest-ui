Model: Neon
Date: 2026-12-27

# `shaglama/npktest-ui` Phase-0 Bootstrap Checklist

- **Upstream Repository**: `https://github.com/shaglama/npktest-ui` (skeleton commit `8aabfed741bb6eaa07a17d0a8b3d48b8b918e503`)
- **Ecosystem Build Tier**: `Tier 4` (Linux-only). It needs nothing above `npkgui` (Tier 3) and can be built as soon as that is; see blueprint section 2.3.
- **Scope**: `28` Work Packages | `12` Frozen Interface Ports | `25` Acceptance Gates

## Included Blueprints
- `research/NPKTEST-UI-MASTER-BLUEPRINT.md`

## Phase-0 Seeds

Each seed compiles with `npkc --extra-picky=no-wildx`, links and exits `0` at `-O0` and `-O2`. A NIKOS pass covers the calls the seed's harness makes with its fixed arguments; it does not cover every input or Nitpick's own traps (`IntOverflow`, `ShiftRange`, ...). See the header of `scripts/verify_seed.sh`.

- `src/seed/npktest_ui_seed.npk`: NIKOS `0` errors, `0` warnings (`656` checks: `536` `Ok`, `120` `Unreachable`)

## Quick Verification Command
```bash
./scripts/verify_seed.sh                  # skips NIKOS, out loud, when it is not installed
./scripts/verify_seed.sh --require-nikos  # CI and before landing
```

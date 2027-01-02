#!/usr/bin/env python3
"""The README: its program is the one in examples/, which passes and fails as it says, and every function, option, rule and word of a scenario that it names is there."""

from pathlib import Path
import re
import subprocess
import tempfile

import suite
from suite import ROOT

TEXT = (ROOT / "README.md").read_text()
EXAMPLE = (ROOT / "examples/counter_test.npk").read_text()

# --- The program
code = re.search(r"```nitpick\n(.*?)```", TEXT, re.S)[1]
for part in code.strip().split("\n\n"):
    assert part in EXAMPLE, f"this isn't in examples/counter_test.npk:\n{part}"
program = suite.Program(ROOT / "examples/counter_test.npk")


def run(level: str, *args: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([f"{program.prefix}.{level}", *args, "--deterministic-report"], cwd=folder, stdout=subprocess.PIPE, text=True, timeout=300)
    return done.returncode, done.stdout


for level in suite.LEVELS:
    code, said = run(level)
    assert code == 0 and "counter: 4 passed, 0 failed, 0 skipped" in said, said
assert run("O2", "--filter=random*", "--seed=2a")[1].count("ok ") == 1
parts = [run("O2", "--list", f"--shard={i}/3")[1].splitlines() for i in range(3)]
assert sorted(sum(parts, [])) == sorted(run("O2", "--list")[1].splitlines())

# --- What it names
given = set()
for module, names in re.findall(r'^pub use "\.\./([^"]+)"\.(\*|\{[^}]*\});', (ROOT / "src/api/npktest_ui_api.npk").read_text(), re.M):
    there = set(re.findall(r"^pub (?:async |thread )?(?:func|struct|enum|trait|error|fixed [\w\[\]]+):(\w+)", (ROOT / "src" / module).read_text(), re.M))
    asked = there if names == "*" else set(re.findall(r"\w+", names))
    assert asked <= there | {"text_of"}, asked - there
    given |= asked
table = TEXT[TEXT.index("| Finding |"):TEXT.index("## Scenarios")]
gone = {n for n in re.findall(r"`([a-z]\w*)`", table) if n not in given | {"fuzz", "check"}}
assert not gone, f"the README has names that the API hasn't: {sorted(gone)}"
options, tool = (re.search(r'HELP = "(.*?)";', (ROOT / "src" / name).read_text())[1] for name in ("runner/options.npk", "bin/npktest_ui_cli.npk"))
for option in set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", TEXT)) - {"--help", "--part", "--references"}:
    assert option in options or option in tool, f"{option} isn't an option"
for words in re.findall(r"^npktest-ui (\w+(?: [a-z]+)?)", TEXT, re.M):
    assert f"npktest-ui {words.split()[0]}" in tool and (not words.startswith("goldens") or f"npktest-ui {words}" in tool), words
rules = {m[1] for p in (ROOT / "src/a11y_audit").glob("*.npk") for m in re.finditer(r'^pub fixed string:RULE_\w+ = "([\w-]+)";', p.read_text(), re.M)}
assert rules == set(re.findall(r"^\| `([a-z-]+)` \|", TEXT, re.M)), rules
words = re.search(r'WORDS = "(.*?)";', (ROOT / "src/locators/scenario.npk").read_text())[1]
for line in re.search(r"## Scenarios.*?```\n(.*?)```", TEXT, re.S)[1].splitlines():
    assert re.search(rf"(?:^|\| |\\n){line.split()[0]} ", words), line
print(f"OK {Path(__file__).name}: the program passes at both levels, and {len(given)} names, {len(rules)} rules and all options are there")

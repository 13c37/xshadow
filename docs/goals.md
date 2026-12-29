# goals

working means: a notice appears when x has flagged an account or post, never a wrong all-clear, in both layouts.

| part | number | today | target | how to measure |
|---|---|---|---|---|
| **whole project** | kinds of flag in the readme seen working on the real x | not measured, needs real examples of each flag in both layouts | all that have an example | released version in violentmonkey, compare with `docs/detection.md` |
| breakage | open github issues reporting something broken | 0 (2026-12-29) | 0 | `gh issue list -R 13c37/xshadow --state open` |
| x basics | x checks in the canary (entry script, stylesheet), not the flag data | 2 of 2 (2026-12-29) | 2 of 2 | `node tests/canary.js` in xtweaks, count `PASS` on the two `x:` lines |

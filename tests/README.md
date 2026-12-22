# tests

release checks: the userscript runs on simulated x.com pages in headless chromium, for the old layout (`fixture.html`, `#react-root` with `data-testid`, react props on dom nodes) and the x-web layout (`fixture_new.html`, a fake react fiber chain and a fake relay store, modelled on x.com in dec 2026). the userscript manager's `GM_*` functions are stand-ins. no real x traffic.

```
pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/suite.py
python tests/nav_suite.py
```

`python tests/suite.py path/to/other.user.js` runs the checks against another copy of the script, e.g. the one on `main`, to see whether a check catches a bug.

covers, on both layouts: every problem (sensitive account, sensitive media and offensive profile, withheld, limited account, sensitive post, age restricted), replies x ranked low, several problems at once, clean posts, posts without data (nothing shown), posts added later, a removed notice coming back, the notice position, profile notices (also a stale or unknown profile), and the per-place settings (own / other people's posts and profiles, the no-problem switches, the own-account-flagged rule, how the logged-in user is found, also late or not at all), the migration of the old settings. the link to x's own report (your own profile and the settings only). the settings panel (defaults, theme, also when x switches it while it is open, layout, credits line, focus trap, full screen at 400px, autosave, two-step reset, esc, the shared `13c37:settings-open` event), a second copy of the script, and page errors.

`python tests/nav_suite.py` checks the **scripts** entry in x's more menu (`nav_fixture.html`, both layouts): one copy of x's settings row right above it with its own icon and no link, x's menu closing, the panel opening at once with one script and holding the focus, the shared list with two where x's menu was, arrow keys in both, closing, x re-rendering its rows, and an older script's nav entry staying hidden.

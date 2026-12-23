# contributing

userscript that shows under x's posts and profiles whether the account or the post is flagged (a rewrite of the shadowban scanner extension); usage, settings and changelog in [README.md](README.md), how the data is read in [docs/detection.md](docs/detection.md).

## git and prs

- work on a branch, open a pr, squash-merge it (title = pr title), then delete the branch.
- ci (`.github/workflows/tests.yml`) runs `node --check` and both playwright suites on every pr, plus actionlint on the workflows. merge only when it is green.
- pin actions to a commit sha with the version as a comment (`uses: actions/checkout@<sha> # v7.0.1`).
- lasting decisions go into this file or `docs/` in the same pr that makes them.

## writing style: lowercase only

everything written in this repo is lowercase: commit messages, pr titles and bodies, issue and review comments, readmes and other docs, headings.
- this includes names and acronyms: x, twitter, github, ci, pr.
- keep the original case only where changing it would break something: code, identifiers, file names and paths, commands, env vars, urls, and anything inside `backticks` or code blocks.
- commits: conventional commits, lowercase subject, e.g. `fix(detect): read the user on the new client`.

## repo-specific rules

### tests

- run `python tests/suite.py` and `python tests/nav_suite.py` (all pass) before every push (setup in [tests/README.md](tests/README.md)).
- a bug fix comes with a check that fails without it; new behaviour comes with checks. the fixtures copy how x builds its data and pages: when x changes them, change the fixture first.
- the suites cannot see the real x: check user-facing changes in the real browser on both layouts before merging.

### releases

- every user-facing change bumps `@version` in the userscript header and adds a `### <version>` entry under `## changelog` in [README.md](README.md), in the same commit. userscript managers update from the raw github url (`@updateURL`), so a merge to `main` is a release.
- the changelog lists user-facing changes only, in plain words.
- `.github/workflows/release.yml` turns a new `@version` on `main` into tag `v<version>` and a github release with that changelog entry as notes and the script attached. never tag or release by hand.

### greasy fork

published as [script 610610](https://greasyfork.org/en/scripts/610610-xshadow). it syncs automatically from `https://raw.githubusercontent.com/13c37/xshadow/main/xshadow.user.js`, so a merged version bump reaches greasy fork without manual steps. the additional info syncs from `https://raw.githubusercontent.com/13c37/xshadow/main/GREASYFORK.md`; update that file when user-facing text changes. the push webhook syncs both files on every push to `main`, so a change to `GREASYFORK.md` alone needs no version bump.

### credit

the idea and the rules come from [shadowban scanner](https://github.com/Robot-Inventor/shadowban-scanner) (mit, robot-inventor). keep the credit in the readme, the license and the panel's credits line; if more of its logic is reused, keep its copyright notice.

### screenshot

`docs/preview.webp` shows the real script on the test page (`tests/fixture_new.html`), styled like an x profile with a made-up account, in the dark frame all 13c37 demos share. never use a real flagged account: it would point at that person. take it again when the notice changes.

`docs/settings.webp` is a real capture of the panel in a normal browser on x, dark theme, default settings, not rendered from the test page. take it again when the panel changes.

### detection

what x exposes changes. a field that is missing is "no data", never "no problem" and never an error; the script shows nothing rather than guess. record what was verified on the real client in `docs/detection.md`.

### x's two layouts

x serves the old react native client (`#react-root`, `data-testid`) or the new one (x-web: entry script `abs.twimg.com/x-web/x-web/entry-client*.js`, no `data-testid`). both must keep working. notes and selectors: twOpenOriginalImage's [docs/x-new-ui-notes.md](https://github.com/13c37/twOpenOriginalImage/blob/main/docs/x-new-ui-notes.md).

### notice placement

the profile notice is one line right under the @handle, above the bio, like a ban line on a game profile; if x draws no handle, under the stats row. posts: under the text (old layout) or above the action bar (new layout).

### testing setup

maintainer: violentmonkey on helium (chromium, windows), dark and light themes.

### related

- [xembed](https://github.com/13c37/xembed), [xsave](https://github.com/13c37/xsave), [twOpenOriginalImage](https://github.com/13c37/twOpenOriginalImage) and [xtweaks](https://github.com/13c37/xtweaks) are the sibling scripts. users run them together, so none may break another.
- they talk through one document event, `13c37:settings-open`: opening one settings panel closes the others. the name is a contract; change it in all scripts in the same release.
- the "Scripts" entry in x's more menu is shared by all of the author's x scripts: whichever comes first adds it, a click fires `13c37:settings-menu` and each script adds its row (`data-13c37-settings`, `data-13c37-menu`). the block is the same in every script; contract and reference code: [xtweaks docs/x-ui-rules.md](https://github.com/13c37/xtweaks/blob/main/docs/x-ui-rules.md) rule 10. change it there first, then in every script.
- the settings panel follows the shared layout in [xtweaks docs/settings-panel.md](https://github.com/13c37/xtweaks/blob/main/docs/settings-panel.md); change it there first, then in every script.
- how the script hooks into x's pages (finding the post, feedback, defaults, the notice's look, selectors) follows the shared rules in [xtweaks docs/x-ui-rules.md](https://github.com/13c37/xtweaks/blob/main/docs/x-ui-rules.md); change them there first, then in every script.

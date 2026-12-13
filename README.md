# xshadow

[![license: mit](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

shows under every post and on every profile on x (twitter) whether the account or the post is flagged: a small green **no problems found**, or a red list of what x has marked. works on the new x layout (x-web) and the old one.

a rewrite as a userscript of the browser extension [shadowban scanner](https://github.com/Robot-Inventor/shadowban-scanner) by robot-inventor (mit), which stopped working on x's new web client.

- **account flagged as sensitive**: x's account-level sensitive flag, or a profile marked as sensitive media or offensive (the usual shadowban sign)
- **withheld**: the account is withheld in the listed countries
- **new or limited account**: x has not given the account full access yet
- **post marked as sensitive** and **post age restricted** (age restriction only where x exposes the data, see [docs/detection.md](docs/detection.md))
- **everything is read from data x already loaded**: no extra requests, nothing is sent anywhere

## install

1. install a userscript manager: [violentmonkey](https://violentmonkey.github.io/), [tampermonkey](https://www.tampermonkey.net/) or [scriptcat](https://docs.scriptcat.org/en/).
2. chrome / edge only: open `chrome://extensions` (or `edge://extensions`), open your manager's **details** and enable **allow user scripts** (on older versions: turn on **developer mode** instead). without this, manifest v3 browsers don't run userscripts.
3. install the script from the [latest github release](https://github.com/13c37/xshadow/releases/latest/download/xshadow.user.js), published automatically for every version ([all releases](https://github.com/13c37/xshadow/releases)), then reload x.com.

updates arrive automatically through your userscript manager.

## usage

open x. every post gets its notice under the text, profiles get one under the header. how the data is read, and what is and isn't verified: [docs/detection.md](docs/detection.md).

settings: userscript manager menu on x.com → **settings**. the panel follows x's light / dark theme, and opening it closes the settings panels of the other 13c37 scripts (and vice versa). changes save as you make them, **reset to defaults** asks twice, `esc` closes it.

| setting | default | what it does |
|---|---|---|
| notice under each post | on | the notice in the timeline, on post pages and in replies |
| notice on profiles | on | the notice under the profile header |
| only when there is a problem | off | hides the green "no problems found" notices |

## troubleshooting

- **no notices at all**: the script isn't running. check that it is enabled for x.com in the manager and, on chrome / edge, that **allow user scripts** is on (install step 2).
- **no notice on some posts**: x did not hand over the data for that post (ads, some embedded cards). the script shows nothing rather than guess.
- **a red notice, but the account is fine** (or the other way round): the flags are x's own account-level signs, and as the original shadowban scanner says, they can give false positives and false negatives. they are a hint, not a verdict.
- **debug**: open devtools (`f12`) → console and filter for `[xshadow]`.

## changelog

### 0.1.0

- first version: notice under posts and on profiles for sensitive accounts, sensitive profile media, offensive profiles, withheld accounts, new or limited accounts and sensitive posts; old and new x layout

## credits

- **13c37**: author
- original idea and the detection rules: [shadowban scanner](https://github.com/Robot-Inventor/shadowban-scanner) by [robot-inventor](https://github.com/Robot-Inventor) (mit). xshadow is a rewrite as a userscript, with new code for x's new layout.

## license

[mit](LICENSE), including the original's copyright notice.

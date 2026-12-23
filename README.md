# xshadow

shows on x (twitter) profiles, and under posts if you turn that on, whether the account or the post is flagged: a short notice with a red dot lists what x has marked. a green **no problems found** is optional. works on the new x layout (x-web) and the old one.

[![greasy fork version](https://img.shields.io/greasyfork/v/610610?label=greasy%20fork)](https://greasyfork.org/en/scripts/610610-xshadow)
[![greasy fork installs](https://img.shields.io/greasyfork/dt/610610?label=installs)](https://greasyfork.org/en/scripts/610610-xshadow)
[![license: mit](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<img src="docs/preview.webp" alt="a notice under the @handle of a made-up profile: account flagged as sensitive (possible shadowban)" width="632">

<sub>the notice on a made-up profile.</sub>

a rewrite as a userscript of the browser extension [shadowban scanner](https://github.com/Robot-Inventor/shadowban-scanner) by robot-inventor (mit). it began when the original did not work on x's new web client; since its version 4.2.0 (december 2026) it does again.

- **account flagged as sensitive**: x's account-level sensitive flag, or a profile marked as sensitive media or offensive (the usual shadowban sign)
- **withheld**: the account is withheld in the listed countries
- **new or limited account**: x has not given the account full access yet
- **post marked as sensitive** and **post age restricted** (age restriction only where x exposes the data, see [docs/detection.md](docs/detection.md))
- **reply ranked low**: on a post's page, x sorted the reply into its **show probable spam** or possibly offensive section at the end
- **x's own report**: your own profile's notice and the settings link x's monthly report on your account, which has labels no script can see
- **everything is read from data x already loaded**: no extra requests, nothing is sent anywhere

## install

1. install a userscript manager: [violentmonkey](https://violentmonkey.github.io/), [tampermonkey](https://www.tampermonkey.net/) or [scriptcat](https://docs.scriptcat.org/en/).
2. chrome / edge only: open `chrome://extensions` (or `edge://extensions`), open your manager's **details** and enable **allow user scripts** (on older versions: turn on **developer mode** instead). without this, manifest v3 browsers don't run userscripts.
3. install the script from **[greasy fork](https://greasyfork.org/en/scripts/610610-xshadow)** or from the [latest github release](https://github.com/13c37/xshadow/releases/latest/download/xshadow.user.js), published automatically for every version ([all releases](https://github.com/13c37/xshadow/releases)), then reload x.com.

<details>
<summary>recommended violentmonkey setting (optional)</summary>

violentmonkey's dashboard → **settings**, then reload the page:

| turn on | what it does |
|---|---|
| **alternative `<page>` mode** | the script starts before the page's own scripts. uses a bit more memory |

</details>

updates arrive automatically through your userscript manager.

## usage

open x. a flagged profile shows its notice right under the @handle. notices on posts are off by default: turn them on in the settings, for your own posts, other people's or both. how the data is read, and what is and isn't verified: [docs/detection.md](docs/detection.md).

settings: **scripts** in x's more menu, right above settings and privacy (or the userscript manager menu → **settings**). with more than one 13c37 script installed, **scripts** lists them and each opens its own panel. the panel follows x's light / dark theme, and opening it closes the settings panels of the other 13c37 scripts (and vice versa). changes save as you make them, **reset to defaults** asks twice, `esc` closes it.

settings are per place, as in the original: **your own** and **other people's**, for posts and for profiles, plus whether to also show the green notice when there is no problem. if your own account is flagged, that counts as a problem on all your own posts and your profile, so they show the notice wherever their switch is on.

<img src="docs/settings.webp" alt="the xshadow settings panel" width="300">

| setting | default | what it does |
|---|---|---|
| posts: your own posts | off | the notice under your own posts |
| posts: other people's posts | off | the notice under everyone else's posts |
| posts: also when there's no problem | off | a post shows the notice only when a problem was found |
| profiles: your own profile | on | the notice under your own @handle |
| profiles: other people's profiles | on | the notice under other profiles |
| profiles: also when there's no problem | off | a profile shows the notice only when a problem was found |

below the switches, **x's own report on your account** opens [x.com/i/under_the_hood](https://x.com/i/under_the_hood): last month's labels on your account and posts, such as spam. only you can see yours, and x wants at least 10 posts in that month and an account at least a year old. the script only links it and reads nothing from it.

"your own" is the account you are logged in with. if the script can't tell which one it is, every post and profile counts as someone else's. changes apply at once.

## troubleshooting

- **no notices at all**: with the default settings that is normal: only flagged profiles show one. to test the script, turn on **also when there's no problem** for profiles and open a profile. still nothing: the script isn't running. check that it is enabled for x.com in the manager and, on chrome / edge, that **allow user scripts** is on (install step 2).
- **no notice on some posts**: by default posts show none, and once turned on, only those with a problem (see the settings above). otherwise x did not hand over the data for that post (ads, some embedded cards): the script shows nothing rather than guess. that is also why **no problems found** is rare on timelines of the new layout: x sends the author's account data only with their profile, see [docs/detection.md](docs/detection.md).
- **a red notice, but the account is fine** (or the other way round): the flags are x's own account-level signs, and as the original shadowban scanner says, they can give false positives and false negatives. they are a hint, not a verdict.
- **"reply ranked low by x"**: that is where x put this reply under this one post, for you. it is not an account flag, and the same person's other replies can rank normally.
- **debug**: open devtools (`f12`) → console and filter for `[xshadow]`.

## changelog

### 0.4.1

- fix: on the new layout, a post without any reply, repost or like got no notice. that is most of the replies x ranks low

### 0.4.0

- new: a link to x's own report on your account, in the notice on your own profile and in the settings. it lists last month's labels that no script can see, such as spam

### 0.3.0

- new: with the notice on for posts, a reply that x moved to the end of the replies (behind **show probable spam**, or marked possibly offensive) says "reply ranked low by x". read from what x already loaded, like the rest
- fix: the profile notice was missing on the reposts tab
- fix: a profile behind a warning of a type the script didn't know showed "no problems found"; it now names the warning
- fix: no more "no problems found" when x sends the account's sensitive flag empty

### 0.2.7

- settings open from **scripts** in x's more menu now, right above settings and privacy, instead of x's left nav. new icons, and the list of several scripts looks like x's own menus.
- until every 13c37 script is updated, older ones show in that list without an icon.

### 0.2.6

- fix: on the new layout, posts could show "no problems found" although x had not sent the author's account data. on a timeline x usually doesn't, so a post there now only shows flags that are really known; the green notice appears once the account data is there, for example after you opened the author's profile
- fix: flags that arrive late still show, and a post never shows another post's result
- fix: settings changed in another open tab are no longer undone by the next change in this one

### 0.2.5

- settings open from **scripts** in x's left nav, right above more. with more than one 13c37 script installed, it lists them and each opens its own panel. the userscript manager menu still works.

### 0.2.4

- lighter script description.

### 0.2.3

- shorter, lowercase script description.

### 0.2.2

- the profile notice is one line right under the @handle, above the bio
- your own posts no longer show the notice by default (turn on "your own posts" for it); your own profile still does, and settings you saved before keep their value
- the notice text is gray like x's own meta lines, only the dot keeps the red or green, so it sits in the background of the post

### 0.2.1

- profiles show the notice only when a problem was found by default (the "also when there's no problem" switch is off); settings you saved before keep their value
- fix: on the new layout, a flagged profile could show "no problems found", or the notice landed in the wrong place or not at all, when the profile was opened from another page or loaded slowly. the notice now waits for the profile header and for the profile's own data

### 0.2.0

- settings per place: your own and other people's posts and profiles, each with its own "also when there's no problem" switch; your own posts and profile always show when your account is flagged. new defaults: own posts, own and other profiles; your old settings carry over

### 0.1.0

- first version: notice under posts and on profiles for sensitive accounts, sensitive profile media, offensive profiles, withheld accounts, new or limited accounts and sensitive posts; old and new x layout

## credits

- **13c37**: author
- original idea and the detection rules: [shadowban scanner](https://github.com/Robot-Inventor/shadowban-scanner) by [robot-inventor](https://github.com/Robot-Inventor) (mit). xshadow is a rewrite as a userscript, with new code for x's new layout.

## license

[mit](LICENSE), including the original's copyright notice.

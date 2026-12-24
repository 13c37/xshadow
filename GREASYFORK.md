**shows on profiles, and under posts if you turn that on, whether the account or the post is flagged on x.** a short notice with a red dot lists what x has marked: account flagged as sensitive, profile marked sensitive or offensive, withheld in countries, new or limited account, post marked as sensitive, post age restricted, reply ranked low by x (probable spam).

<img src="https://raw.githubusercontent.com/13c37/xshadow/main/docs/preview.webp" alt="a notice under the @handle of a made-up profile: account flagged as sensitive (possible shadowban)" width="632">

<sub>the notice on a made-up profile.</sub>

<img src="https://raw.githubusercontent.com/13c37/xshadow/main/docs/settings.webp" alt="the xshadow settings panel" width="300">

**works on the new x layout** (x-web) **and the old one.** everything is read from data x already loaded, nothing is sent anywhere.

a rewrite as a userscript of the shadowban scanner extension by robot-inventor (mit). it began when the original did not work on x's new web client; since its version 4.2.0 (december 2026) it does again.

### usage
- open x: a flagged profile shows its notice right under the @handle
- notices on posts and the green "no problems found" are off by default, turn them on in the settings
- settings: **scripts** in x's more menu, or userscript manager menu → **settings** (per place: your own and other people's posts and profiles, and whether to also show "no problems found")
- your own profile's notice and the settings link x's own monthly report on your account, which has labels no script can see, such as spam

the flags are x's own account-level signs and can be wrong: a flagged account may be fine, and an unflagged one may still be limited.

source, changelog & bug reports: [github.com/13c37/xshadow](https://github.com/13c37/xshadow)

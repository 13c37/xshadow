**shows on profiles, and under posts if you turn that on, whether the account or the post is flagged on x.** a short notice with a red dot lists what x has marked: account flagged as sensitive, profile marked sensitive or offensive, withheld in countries, new or limited account, post marked as sensitive, post age restricted, reply ranked low by x (probable spam).

<img src="https://raw.githubusercontent.com/13c37/xshadow/main/docs/preview.webp" alt="a notice under the @handle of a made-up profile: account flagged as sensitive (possible shadowban)" width="632">

<sub>the notice on a made-up profile.</sub>

<img src="https://raw.githubusercontent.com/13c37/xshadow/main/docs/settings.webp" alt="the xshadow settings panel" width="300">

**works on the new x layout** (x-web) **and the old one.** everything is read from data x already loaded, nothing is sent anywhere.

a rewrite as a userscript of the shadowban scanner extension by robot-inventor (mit), which stopped working on x's new web client.

### usage
- open x: a flagged profile shows its notice right under the @handle
- notices on posts and the green "no problems found" are off by default, turn them on in the settings
- settings: userscript manager menu → **settings** (per place: your own and other people's posts and profiles, and whether to also show "no problems found")

the flags are x's own account-level signs and can be wrong in both directions: a hint, not a verdict.

source, changelog & bug reports: [github.com/13c37/xshadow](https://github.com/13c37/xshadow)

**shows under every post and on profiles whether the account or the post is flagged on x.** a small green "no problems found", or a red list: account flagged as sensitive, profile marked sensitive or offensive, withheld in countries, new or limited account, post marked as sensitive, post age restricted.

<img src="https://raw.githubusercontent.com/13c37/xshadow/main/docs/notices.webp" alt="notices from xshadow: a profile flagged as sensitive, a post with no problems found, and a post with four flags" width="500">

**works on the new x layout** (x-web) **and the old one.** everything is read from data x already loaded, nothing is sent anywhere.

a rewrite as a userscript of the shadowban scanner extension by robot-inventor (mit), which stopped working on x's new web client.

### usage
- open x, the notices are there
- settings: userscript manager menu → **settings** (per place: your own and other people's posts and profiles, and whether to also show "no problems found")

<img src="https://raw.githubusercontent.com/13c37/xshadow/main/docs/settings.webp" alt="the xshadow settings panel" width="360">

the flags are x's own account-level signs and can be wrong in both directions: a hint, not a verdict.

source, changelog & bug reports: [github.com/13c37/xshadow](https://github.com/13c37/xshadow)

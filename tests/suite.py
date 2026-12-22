"""Release checks for xshadow.

Runs the userscript in headless Chromium on simulated x.com pages for the old layout (fixture.html: react props on dom
nodes) and the x-web layout (fixture_new.html: a fake fiber chain and a fake relay store). The userscript manager's
GM_* functions are stand-ins; no real x traffic.

    pip install -r tests/requirements.txt && python -m playwright install chromium
    python tests/suite.py                # tests ../xshadow.user.js
    python tests/suite.py path/to/other.user.js
"""
import asyncio, json, os, sys, urllib.parse
from pathlib import Path
from playwright.async_api import async_playwright

BASE = Path(__file__).resolve().parent
SCRIPT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE.parent / 'xshadow.user.js'
R = []

def check(name, ok, info=''):
    R.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (('  [' + str(info) + ']') if info != '' else ''), flush=True)

# runs before the userscript, at document start: stand-ins for the userscript manager
SHIMS = r"""(() => {
  const Q = new URLSearchParams(location.search);
  window.__menu = []; window.__opened = 0;
  if (Q.get('cfg') && localStorage.getItem('gm:settings') === null) localStorage.setItem('gm:settings', Q.get('cfg'));
  window.GM_info = { script: { version: 'TEST' } };
  window.unsafeWindow = window;
  window.GM_getValue = (k, d) => { const v = localStorage.getItem('gm:' + k); return v === null ? d : JSON.parse(v); };
  window.GM_setValue = (k, v) => localStorage.setItem('gm:' + k, JSON.stringify(v));
  window.GM_registerMenuCommand = (name, fn) => window.__menu.push({ name, fn });
  window.GM_addStyle = (css) => {
    const s = document.createElement('style');
    s.textContent = css;
    const add = () => (document.head || document.documentElement).append(s);
    document.documentElement ? add() : document.addEventListener('DOMContentLoaded', add);
  };
  document.addEventListener('13c37:settings-open', () => window.__opened++);
})();"""

def cfg(**kw): return 'cfg=' + urllib.parse.quote(json.dumps(kw))
# every place on: the problem checks below look at all posts, not only the maintainer's defaults
ALL = cfg(postsOwn=True, postsOthers=True, postsClean=True, profileOwn=True, profileOthers=True, profileClean=True)
KEYS = ['postsOwn', 'postsOthers', 'postsClean', 'profileOwn', 'profileOthers', 'profileClean']
DEFAULTS = {'postsOwn': False, 'postsOthers': False, 'postsClean': False, 'profileOwn': True, 'profileOthers': True, 'profileClean': False}

async def setup(p, layout='old', path='/home', query='', copies=1):
    b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None)
    ctx = await b.new_context(viewport={'width': 1280, 'height': 900})
    st = {'errs': []}
    html = (BASE / ('fixture.html' if layout == 'old' else 'fixture_new.html')).read_text(encoding='utf-8')
    async def x(r): await r.fulfill(body=html, content_type='text/html')
    await ctx.route('https://x.com/**', x)
    await ctx.add_init_script(SHIMS)
    for _ in range(copies):
        await ctx.add_init_script(path=SCRIPT)
    pg = await ctx.new_page()
    pg.on('pageerror', lambda e: st['errs'].append(str(e)))
    await goto(pg, 'https://x.com' + path + query)
    return b, pg, st

async def goto(pg, url):
    await pg.goto(url)
    await pg.wait_for_function('window.__ready === true')
    await pg.wait_for_timeout(700)

async def ev(pg, js, arg=None): return await pg.evaluate(js, arg)

# post id -> [number of notices, state, lines]; only top-level articles (a quoted post inside is not scanned)
NOTES = """() => Object.fromEntries([...document.querySelectorAll('article')].filter((a) => !a.parentElement.closest('article')).map((a) => {
  const n = [...a.querySelectorAll('.xshadow-note')];
  return [a.id.slice(1), [n.length, n[0]?.dataset.state ?? null, n[0] ? [...n[0].lastElementChild.children].map((d) => d.textContent) : []]];
}))"""
PROFILE = """() => { const n = [...document.querySelectorAll('.xshadow-note[data-profile]')];
  return [n.length, n[0]?.dataset.state ?? null, n[0] ? [...n[0].lastElementChild.children].map((d) => d.textContent) : [], n[0]?.previousElementSibling?.id ?? null]; }"""

OK = [1, 'ok', ['no problems found']]
NONE = [0, None, []]
def bad(*lines): return [1, 'bad', list(lines)]
FLAG = 'account flagged as sensitive (possible shadowban)'
MEDIA = 'profile marked as sensitive media'
OFFENSIVE = 'profile marked as offensive'
LIMITED = 'new or limited account'
PSENS = 'post marked as sensitive'
AGE = 'post age restricted'
SPAM = 'reply ranked low by x (probable spam)'
ABUSE = 'reply ranked low by x (possibly offensive)'
ODD = 'profile behind a warning by x (fake account)'

def expected(layout):
    e = {
        '1001': OK, '1002': bad(FLAG), '1003': bad(MEDIA), '1004': bad(OFFENSIVE), '1005': bad('account withheld in de, tr'),
        '1006': bad(LIMITED), '1007': bad(PSENS), '1008': bad(AGE), '1011': NONE, '1012': NONE, '1014': OK,
        '1013': bad(FLAG, 'account withheld in fr', LIMITED, PSENS), '1016': OK, '1017': bad(PSENS),
        '1018': bad(SPAM), '1019': bad(ABUSE), '1020': OK, '1021': bad(ODD),
    }
    if layout == 'old':
        e.update({'1009': bad(AGE), '1010': OK})
    else:
        e.update({'1009': OK, '1010': OK, '1015': bad(FLAG), '1022': NONE})
    return e

# ── layouts ──────────────────────────────────────────────────────────────────
async def layout_checks(p, layout):
    T = 'N' if layout == 'new' else 'O'
    b, pg, st = await setup(p, layout, '/home', '?' + ALL)
    got, want = await ev(pg, NOTES), expected(layout)
    def only(*ids): return {k: got.get(k) for k in ids} == {k: want[k] for k in ids}
    check(f'{T}1 clean account and post: green "no problems found"', only('1001', '1014'), {k: got.get(k) for k in ('1001', '1014')})
    check(f'{T}2 account flagged as sensitive (user.possibly_sensitive)', only('1002'), got.get('1002'))
    check(f'{T}3 profile interstitial sensitive_media', only('1003'), got.get('1003'))
    check(f'{T}4 profile interstitial offensive_profile_content', only('1004'), got.get('1004'))
    check(f'{T}5 withheld in countries listed', only('1005'), got.get('1005'))
    check(f'{T}6 has_graduated_access false: new or limited account', only('1006'), got.get('1006'))
    check(f'{T}7 post possibly_sensitive', only('1007'), got.get('1007'))
    check(f'{T}8 age restricted: possibly_sensitive and possibly_sensitive_editable false', only('1008'), got.get('1008'))
    if layout == 'old':
        check(f'{T}9 old client: blurred image interstitial counts as age restricted; props found by search when the usual path moved', only('1009', '1010'), {k: got.get(k) for k in ('1009', '1010')})
    else:
        check(f'{T}9 new client: store context given as the environment itself, field keys with arguments, repost: the shown post wins',
              only('1009', '1010', '1015'), {k: got.get(k) for k in ('1009', '1010', '1015')})
    check(f'{T}10 several problems listed together, account first then post', only('1013'), got.get('1013'))
    check(f'{T}11 missing or broken data shows nothing (no tweet, no user, unknown record)', only('1011', '1012'), {k: got.get(k) for k in ('1011', '1012')})
    check(f'{T}11b replies x put in its low ranked sections, a normal reply stays clean', only('1018', '1019', '1020'), {k: got.get(k) for k in ('1018', '1019', '1020')})
    check(f'{T}11c a profile warning of a type without its own text is a problem, never "no problems found"', only('1021'), got.get('1021'))
    if layout == 'new':
        check(f'{T}11d account flag present but null: no data, not "no problems found"', only('1022'), got.get('1022'))
    check(f'{T}12 every post checked: nothing left out, nothing doubled', got == want, {k: v for k, v in got.items() if want.get(k) != v})

    where = await ev(pg, """() => { const n = document.querySelector('#t1002 .xshadow-note');
      return [n.previousElementSibling?.dataset.testid ?? null, n.nextElementSibling?.getAttribute('role'), n.closest('article').id]; }""")
    # old: right after the post's own text; x-web (no stable text selector): right before the action bar
    check(f'{T}13 notice sits under the post text', where == (['tweetText', None, 't1002'] if layout == 'old' else [None, 'group', 't1002']), where)
    if layout == 'new':
        where = await ev(pg, "() => { const n = document.querySelector('#t1018 .xshadow-note'); return [!!n?.nextElementSibling?.querySelector(':scope > [data-engagement-action=\"like\"]'), n?.closest('article').id]; }")
        check('N13b a post without counts, whose action bar has no role, gets its notice in the same place', where == [True, 't1018'], where)

    await ev(pg, "() => { window.__posts = []; const a = addPost({ id: '2001', tweet: " + ("{ user: { screen_name: 'late', possibly_sensitive: true, has_graduated_access: true, profile_interstitial_type: '', withheld_in_countries: [] } }" if layout == 'old' else "(() => { return window.__late; })()") + " }); }") if layout == 'old' else None
    if layout == 'new':
        # a later post needs a record: add through the page's own helpers
        await ev(pg, "() => { const u = makeUser('late', { possibly_sensitive: true }); addPost({ id: '2001', tweet: makeTweet('2001', u) }); }")
    await pg.wait_for_timeout(400)
    for _ in range(5):  # unrelated mutations must not add notices
        await ev(pg, "() => document.body.append(document.createElement('i'))")
    await pg.wait_for_timeout(300)
    got = await ev(pg, NOTES)
    check(f'{T}14 a post added later is checked once, the others stay single', got.get('2001') == bad(FLAG) and got.get('1001') == OK, (got.get('2001'), got.get('1001')))

    # a notice that react throws away is put back (same post, no second read needed)
    await ev(pg, "() => document.querySelector('#t1002 .xshadow-note').remove()")
    await pg.wait_for_timeout(300)
    got = await ev(pg, NOTES)
    check(f'{T}15 a removed notice comes back, once', got.get('1002') == bad(FLAG), got.get('1002'))
    check(f'{T}16 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

    # profile
    path_ok = '/nasa'
    b, pg, st = await setup(p, layout, path_ok, '?' + ALL)
    got = await ev(pg, PROFILE)
    below = 'uname' if layout == 'old' else 'handle'
    check(f'{T}17 profile: green notice under the name and handle', got == [1, 'ok', ['no problems found'], below], got)
    await b.close()
    # x's profile tabs keep the header; the reposts tab came with x-web (checked on x.com, 22 dec 2026)
    tabs = {}
    for tab in ('with_replies', 'reposts', 'media'):
        b, pg, st = await setup(p, layout, f'/nasa/{tab}', '?' + ALL)
        tabs[tab] = (await ev(pg, PROFILE))[0]
        await b.close()
    check(f'{T}17b profile: the notice shows on the profile\'s tabs too', set(tabs.values()) == {1}, tabs)
    flagged = '/flagged' if layout == 'old' else '/nasa'
    b, pg, st = await setup(p, layout, flagged, '?flag=1&' + ALL)
    got = await ev(pg, PROFILE)
    lines = [FLAG + ' · account withheld in de'] if layout == 'old' else [FLAG]
    check(f'{T}18 profile: flagged account shows its problems on one line', got == [1, 'bad', lines, below], got)
    await b.close()
    if layout == 'new':
        b, pg, st = await setup(p, layout, '/carol', '?' + ALL)
        got = await ev(pg, PROFILE)
        check(f'{T}19 profile: account found in the store by its screen name when no fragment is on the way up', got == [1, 'bad', [FLAG], 'handle'], got)
        await b.close()
    else:
        b, pg, st = await setup(p, layout, '/stale', '?' + ALL)
        got = await ev(pg, PROFILE)
        check(f'{T}19 profile: props of another account (stale after navigation) are not shown', got[0] == 0, got)
        await b.close()
    b, pg, st = await setup(p, layout, '/home', '?' + ALL)
    got = await ev(pg, PROFILE)
    check(f'{T}20 no profile notice on the home timeline', got[0] == 0, got)
    check(f'{T}21 no page errors on profiles', not st['errs'], st['errs'][:2])
    await b.close()

async def places(p, layout):
    T = 'N' if layout == 'new' else 'O'
    full = expected(layout)
    shown = lambda got: {k for k, v in got.items() if v[0]}
    greens = lambda got: {k for k, v in got.items() if v[1] == 'ok'}
    reds = {k for k, v in full.items() if v[1] == 'bad'}
    async def posts(query, path='/home'):
        b, pg, st = await setup(p, layout, path, query)
        got = await ev(pg, NOTES)
        await b.close()
        return got, st['errs']

    got, errs = await posts('')
    check(f'{T}22 defaults, posts: no post notices (own and others off)', not shown(got) and not errs, (shown(got), errs))
    got, _ = await posts('?' + cfg(postsOwn=True, postsOthers=True))
    check(f'{T}23 other people\'s posts on: every problem shows, no green notice', shown(got) == reds | {'1017'} and not greens(got), sorted(shown(got) ^ (reds | {'1017'})))
    got, _ = await posts('?' + cfg(postsOwn=False, postsOthers=True, postsClean=True))
    check(f'{T}24 own posts off, others + no-problem on: everything but your own posts', shown(got) == set(full) - {'1011', '1012', '1016', '1017', '1022'}, sorted(set(full) - shown(got)))
    got, _ = await posts('?' + cfg(postsOwn=True, postsClean=True))
    check(f'{T}25 no-problem on, others off: your clean post gets the green notice too, the others stay hidden', shown(got) == {'1016', '1017'} and got['1016'] == OK and got['1017'] == bad(PSENS), shown(got))
    got, _ = await posts('?' + cfg(postsOwn=False, postsOthers=False, postsClean=True))
    check(f'{T}26 own and others off: no post notice at all', not shown(got), shown(got))
    got, _ = await posts('?' + cfg(postsOthers=True, postsClean=True, postsOwn=True))
    check(f'{T}27 all post switches on: all posts, green for clean ones', got == {k: v for k, v in full.items()} | {k: v for k, v in got.items() if k not in full}, {k: v for k, v in got.items() if full.get(k) != v})

    # your own account flagged: all your posts and the profile show, with the no-problem switches off (the defaults here)
    got, _ = await posts('?meflag=1&' + cfg(postsOwn=True))
    check(f'{T}28 own account flagged: your clean post shows the problem although "no problem" is off; others stay hidden', shown(got) == {'1016', '1017'} and got['1016'] == bad(FLAG) and got['1017'] == bad(FLAG, PSENS), (got['1016'], got['1017']))
    got, _ = await posts('?meflag=1&' + cfg(postsOwn=False))
    check(f'{T}29 own account flagged but own posts off: nothing', not shown(got), shown(got))

    # who is "you": the viewer. nav link / store (new), the profile tab (old); logged out: all are other people's
    got, _ = await posts('?nolog=1')
    check(f'{T}30 viewer unknown (logged out): nothing shown with the defaults (others off)', not shown(got), shown(got))
    got, _ = await posts('?nolog=1&' + cfg(postsOwn=False, postsOthers=True, postsClean=True))
    check(f'{T}31 viewer unknown: your posts count as other people\'s', {'1016', '1017'} <= shown(got), shown(got))
    if layout == 'new':
        got, _ = await posts('?nonav=1&' + cfg(postsOwn=True))
        check(f'{T}32 viewer found in the relay store (Viewer -> user_results -> result) when the nav has no profile link', shown(got) == {'1017'}, shown(got))
        got, _ = await posts('?nonav=1&nolog=1&' + cfg(postsOwn=False, postsOthers=True, postsClean=True))
        check(f'{T}32b no nav link and no Viewer record: unknown', {'1016', '1017'} <= shown(got), shown(got))
    b, pg, st = await setup(p, layout, '/home', '?late=1&' + cfg(postsOwn=False, postsOthers=True, postsClean=True))
    first = shown(await ev(pg, NOTES))
    await pg.wait_for_timeout(2500)
    later = shown(await ev(pg, NOTES))
    check(f'{T}33 viewer found later (the nav loads late): places are redone, your own posts go', {'1016', '1017'} <= first and not ({'1016', '1017'} & later) and '1001' in later, (first & {'1016', '1017'}, later & {'1016', '1017'}))
    check(f'{T}34 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

    # profiles
    async def profile(path, query=''):
        b, pg, st = await setup(p, layout, path, query)
        got = await ev(pg, PROFILE)
        await b.close()
        return got[0], got[1]
    flagged = '/nasa' if layout == 'new' else '/flagged'
    check(f'{T}35 defaults, profiles: only when there is a problem, your own and other people\'s',
          [await profile('/me'), await profile('/nasa'), await profile(flagged, '?flag=1' if layout == 'new' else ''), await profile('/me', '?meflag=1')] == [(0, None), (0, None), (1, 'bad'), (1, 'bad')])
    check(f'{T}36 own profile off: only other people\'s', [await profile('/me', '?' + cfg(profileOwn=False, profileClean=True)), await profile('/nasa', '?' + cfg(profileOwn=False, profileClean=True))] == [(0, None), (1, 'ok')])
    check(f'{T}37 other people\'s profiles off: only your own', [await profile('/me', '?' + cfg(profileOthers=False, profileClean=True)), await profile('/nasa', '?' + cfg(profileOthers=False, profileClean=True))] == [(1, 'ok'), (0, None)])
    check(f'{T}38 profile no-problem off: a clean profile shows nothing, a flagged one still does',
          [await profile('/nasa', '?' + cfg(profileClean=False)), await profile('/nasa', '?flag=1&' + cfg(profileClean=False))] == [(0, None), (1, 'bad')] if layout == 'new' else
          [await profile('/nasa', '?' + cfg(profileClean=False)), await profile('/flagged', '?' + cfg(profileClean=False))] == [(0, None), (1, 'bad')])
    check(f'{T}39 own account flagged: your profile shows the problem although "no problem" is off',
          await profile('/me', '?meflag=1&' + cfg(profileClean=False)) == (1, 'bad') and await profile('/me', '?' + cfg(profileClean=False)) == (0, None))
    check(f'{T}40 viewer unknown: your profile counts as someone else\'s', await profile('/me', '?nolog=1&' + cfg(profileOwn=False, profileClean=True)) == (1, 'ok'))
    if layout == 'new':
        async def late(query):
            b, pg, st = await setup(p, layout, '/nasa', query)
            await pg.wait_for_timeout(3500)
            got = await ev(pg, PROFILE)
            await b.close()
            return got[0], got[1], got[3]
        check(f'{T}41 profile drawn late (old page\'s h1, stats later, partial record first, busy dom): one notice under the handle with the real state',
              [await late('?late=1&flag=1'), await late('?late=1&' + cfg(profileClean=True))] == [(1, 'bad', 'handle'), (1, 'ok', 'handle')],
              [await late('?late=1&flag=1')])

async def migration(p):
    async def after(old):
        b, pg, st = await setup(p, 'new', '/home', '?' + cfg(**old))
        await ev(pg, "() => window.__menu[0].fn()")
        panel = await ev(pg, "() => Object.fromEntries([...document.querySelectorAll('.xshadow-overlay input')].map((i) => [i.dataset.key, i.checked]))")
        stored = await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")
        await b.close()
        return panel, stored
    def want(**kw): return {**DEFAULTS, **kw}
    cases = [
        ('M1 old posts:false turns both post switches off', {'posts': False}, want(postsOwn=False, postsOthers=False)),
        ('M2 old profile:false turns both profile switches off', {'profile': False}, want(profileOwn=False, profileOthers=False)),
        ('M3 old onlyProblems:true turns both no-problem switches off', {'onlyProblems': True}, want(postsClean=False, profileClean=False)),
        ('M4 old keys at their old defaults: the new defaults', {'posts': True, 'profile': True, 'onlyProblems': False}, want()),
        ('M5 all old keys together', {'posts': False, 'profile': False, 'onlyProblems': True},
         want(postsOwn=False, postsOthers=False, profileOwn=False, profileOthers=False, postsClean=False, profileClean=False)),
        ('M6 missing and unknown keys take the new defaults, known new keys stay', {'postsOthers': True, 'foo': 1, 'profileClean': 'x'}, want(postsOthers=True)),
    ]
    for name, old, new in cases:
        panel, stored = await after(old)
        legacy = any(k in old for k in ('posts', 'profile', 'onlyProblems'))
        check(name + (' (stored in the new keys, old ones gone)' if legacy else ''), panel == new and (stored == new if legacy else True), (panel, stored))

# ── settings ─────────────────────────────────────────────────────────────────
async def settings(p):
    b, pg, st = await setup(p, 'new')
    panel = """() => { const o = document.querySelector('.xshadow-overlay'); if (!o) return null;
        const v = Object.fromEntries([...o.querySelectorAll('input')].map((i) => [i.dataset.key, i.checked]));
        return { ...v, sections: [...o.querySelectorAll('h3')].map((h) => h.textContent), labels: [...o.querySelectorAll('.xshadow-row > span:first-child')].map((e) => e.firstChild.textContent),
                 dark: o.firstElementChild.classList.contains('xshadow-dark'), version: o.querySelector('.xshadow-version').textContent,
                 scheme: getComputedStyle(o.firstElementChild).colorScheme }; }"""
    async def open_panel():
        await ev(pg, "() => window.__menu.find((m) => m.name === 'settings').fn()")
        return await ev(pg, panel)
    names = await ev(pg, '() => window.__menu.map((m) => m.name)')
    check('S1 settings: one menu command, "settings"', names == ['settings'], names)
    got = await open_panel()
    defaults = DEFAULTS
    check('S2 settings: shows the defaults (own posts, own and other people\'s profiles, no-problem for profiles)', got and {k: got[k] for k in defaults} == defaults, got)
    check('S2b settings: sections "posts" and "profiles", three switches each and the report link, lowercase labels',
          got and got['sections'] == ['posts', 'profiles'] and got['labels'] == ['your own posts', "other people's posts", "also when there's no problem", 'your own profile', "other people's profiles", "also when there's no problem", "x's own report on your account"], got)
    check("S3 settings: dark like x's dark theme, version shown", got and got['dark'] and got['scheme'] == 'dark' and got['version'] == 'vTEST', got)
    got = await ev(pg, """() => { const r = document.querySelector('.xshadow-panel').getBoundingClientRect(), h = document.querySelector('.xshadow-panel header').getBoundingClientRect();
        return { centred: Math.abs(r.left + r.width / 2 - innerWidth / 2) < 2 && Math.abs(r.top + r.height / 2 - innerHeight / 2) < 2, header: h.height > 30 && h.top >= r.top }; }""")
    check('S14 settings: centred with its header', got == {'centred': True, 'header': True}, got)
    got = await ev(pg, "() => { const o = document.querySelector('.xshadow-overlay'), p = o.querySelector('.xshadow-panel'), hd = o.querySelector('header'), ft = o.querySelector('footer'), r = o.querySelector('.xshadow-reset'), c = o.querySelector('.xshadow-credits');"
                       " return { header: [...hd.children].map((e) => e.className || e.tagName), name: hd.querySelector('h2 a').href, footer: [...ft.children].map((e) => e.className),"
                       "  by: ft.querySelector('.xshadow-by').textContent, me: ft.querySelector('.xshadow-by a').href, credits: c.textContent, creditLinks: [...c.querySelectorAll('a')].map((a) => a.href),"
                       "  creditsFirst: c.getBoundingClientRect().bottom <= r.getBoundingClientRect().top + 1, red: getComputedStyle(r).color,"
                       "  lines: [getComputedStyle(hd).borderBottomWidth, getComputedStyle(ft).borderTopWidth], height: Math.round(hd.getBoundingClientRect().height),"
                       "  width: Math.round(p.getBoundingClientRect().width), labelled: document.getElementById(p.getAttribute('aria-labelledby')).tagName,"
                       "  rows: Math.min(...[...o.querySelectorAll('.xshadow-row')].map((e) => e.getBoundingClientRect().height)) >= 44, save: [...o.querySelectorAll('button')].some((b) => b.textContent === 'save') }; }")
    check('S16 settings: name (repo link) and version left, close right; credits line, reset left, maintained by 13c37 right; solid bars, 600 wide, 44px rows, no save button',
          got == {'header': ['H2', 'xshadow-x'], 'name': 'https://github.com/13c37/xshadow', 'footer': ['xshadow-credits', 'xshadow-link xshadow-reset', 'xshadow-by'], 'by': 'maintained by 13c37',
                  'me': 'https://github.com/13c37', 'credits': 'original idea: shadowban scanner by robot-inventor (mit)',
                  'creditLinks': ['https://github.com/Robot-Inventor/shadowban-scanner', 'https://github.com/Robot-Inventor'], 'creditsFirst': True,
                  'red': 'rgb(244, 33, 46)', 'lines': ['1px', '1px'], 'height': 53, 'width': 600, 'labelled': 'H2', 'rows': True, 'save': False}, got)
    await ev(pg, "() => document.querySelector('.xshadow-panel').focus()")
    focus = []
    for keys in ('Shift+Tab', 'Tab'):
        await pg.keyboard.press(keys); focus.append(await ev(pg, "() => document.activeElement.textContent"))
    check('S17 settings: tab stays inside the dialog', focus == ['13c37', 'xshadow'], focus)
    vp = pg.viewport_size
    await pg.set_viewport_size({'width': 400, 'height': 700}); await pg.wait_for_timeout(100)
    got = await ev(pg, "() => { const p = document.querySelector('.xshadow-panel').getBoundingClientRect(); return [Math.round(p.left), Math.round(p.top), Math.round(p.width), Math.round(p.height)]; }")
    check('S18 settings: at 400px wide the panel fills the screen', got == [0, 0, 400, 700], got)
    await pg.set_viewport_size(vp)
    check('S4 settings: announces itself on the shared 13c37:settings-open event', await ev(pg, 'window.__opened') == 1)
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(50)
    check('S5 settings: esc closes', await ev(pg, panel) is None)
    await open_panel()
    await ev(pg, "() => document.dispatchEvent(new CustomEvent('13c37:settings-open'))")
    check("S6 settings: another script's panel closes this one", await ev(pg, panel) is None)
    await open_panel()
    await pg.click('.xshadow-overlay input[data-key=postsOthers]')
    await pg.wait_for_timeout(200)
    stored = await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")
    got = await ev(pg, NOTES)
    check('S7 settings: changes save as they are made', stored == {**defaults, 'postsOthers': True}, stored)
    check("S8 settings: and act at once (other people's problem posts appear, no green ones)", got['1002'] == bad(FLAG) and got['1001'] == NONE, (got['1002'], got['1001']))
    await pg.click('.xshadow-overlay input[data-key=postsClean]')
    await pg.wait_for_timeout(200)
    got = await ev(pg, NOTES)
    check('S8b settings: no-problem on makes the green notices appear', got['1001'] == OK, got['1001'])
    await pg.click('.xshadow-overlay input[data-key=postsOthers]')
    await pg.wait_for_timeout(200)
    got = await ev(pg, NOTES)
    check('S9 settings: own and others off removes every post notice', all(v[0] == 0 for v in got.values()), got.get('1002'))
    await pg.click('.xshadow-overlay .xshadow-x'); await pg.wait_for_timeout(50)
    await goto(pg, 'https://x.com/home')
    got = await open_panel()
    check('S10 settings: kept after a reload', got and got['postsOwn'] is False and got['postsOthers'] is False and got['postsClean'] is True, got)
    await pg.click('.xshadow-overlay .xshadow-reset')
    first = [await ev(pg, "() => document.querySelector('.xshadow-reset').textContent"), await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")]
    await pg.click('.xshadow-overlay .xshadow-reset')
    await pg.wait_for_timeout(300)
    got = await ev(pg, panel)
    stored = await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")
    notes = await ev(pg, NOTES)
    check('S11 settings: reset asks once more, then refills the form, stores the defaults and the post notices follow them',
          first == ['click again to reset', {**defaults, 'postsOwn': False, 'postsClean': True, 'postsOthers': False}] and {k: got[k] for k in defaults} == defaults and stored == defaults and notes['1017'] == NONE,
          (first, got, stored))
    await pg.click('.xshadow-overlay .xshadow-x'); await pg.wait_for_timeout(50)
    await goto(pg, 'https://x.com/home?light=1')
    got = await open_panel()
    check("S12 settings: light like x's light theme", got and got['dark'] is False, got)
    await ev(pg, "() => { document.documentElement.dataset.theme = 'dark' }"); await pg.wait_for_timeout(100)
    got = await ev(pg, panel)
    check('S12b settings: follows x to dark while open (new layout: data-theme)', got is not None and got['dark'] is True, got)
    await ev(pg, "() => { delete document.documentElement.dataset.theme; document.body.style.backgroundColor = 'rgb(255, 255, 255)' }"); await pg.wait_for_timeout(100)
    got = await ev(pg, panel)
    check('S12c settings: follows x to light while open (old layout: body background)', got is not None and got['dark'] is False, got)
    check('S13 settings: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

async def report(p):
    """the link to x's own visibility report: only where it is about you"""
    url = 'https://x.com/i/under_the_hood'
    links = "() => [...document.querySelectorAll('.xshadow-note')].map((n) => [n.lastElementChild.textContent, ...[...n.querySelectorAll('a')].map((a) => [a.href, a.target, a.rel])])"
    async def notes(layout, path, query):
        b, pg, st = await setup(p, layout, path, query)
        got = await ev(pg, links)
        await b.close()
        return got, st['errs']
    link = [url, '_blank', 'noopener']
    posts_off = cfg(profileClean=True)
    for layout, T in (('new', 'N'), ('old', 'O')):
        flagged, e1 = await notes(layout, '/me', '?meflag=1')
        clean, e2 = await notes(layout, '/me', '?' + posts_off)
        check(f"U1{T} your own profile's notice links x's own report, flagged or not", flagged == [[FLAG + " · x's own report", link]] and clean == [["no problems found · x's own report", link]], (flagged, clean))
        other, e3 = await notes(layout, '/nasa', '?' + posts_off)
        anon, e4 = await notes(layout, '/me', '?nolog=1&' + posts_off)
        check(f'U2{T} no link on someone else\'s profile, or while it is unknown who you are', other == [['no problems found']] and anon == [['no problems found']], (other, anon))
        posts, e5 = await notes(layout, '/home', '?' + ALL)
        check(f'U3{T} no link under posts, no page errors', len(posts) > 10 and all(len(n) == 1 for n in posts) and not (e1 + e2 + e3 + e4 + e5), [n for n in posts if len(n) > 1])
    b, pg, st = await setup(p, 'new')
    await ev(pg, "() => window.__menu[0].fn()")
    got = await ev(pg, """() => { const a = document.querySelector('.xshadow-panel main a.xshadow-row'); if (!a) return null;
        const r = a.getBoundingClientRect(); return [a.href, a.target, a.rel, a.closest('section').querySelector('h3').textContent, r.height >= 44]; }""")
    check("U4 settings: a row under profiles opens x's own report", got == [url, '_blank', 'noopener', 'profiles', True], got)
    await b.close()

async def second_copy(p):
    b, pg, st = await setup(p, 'new', copies=2)
    menu = await ev(pg, '() => window.__menu.length')
    got = await ev(pg, "() => document.querySelectorAll('.xshadow-note').length")
    one = await setup_count(pg)
    check('C1 a second copy of the script stays inactive', menu == 1 and got == one, (menu, got, one))
    check('C2 second copy: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

async def partial_data(p):
    """new layout: a timeline author's record has no account fields; the post's own flag is there"""
    partial = """(name) => { const u = makeUser(name, { possibly_sensitive: true, withheld: ['de'] }); const r = records[u];
        window.__full = { ...r }; for (const k of ['possibly_sensitive', 'has_graduated_access', 'profile_metadata', 'legacy']) delete r[k]; return u; }"""
    b, pg, st = await setup(p, 'new', '/home', '?' + ALL)
    await ev(pg, f"""() => {{ const u = ({partial})('part');
        addPost({{ id: '3001', tweet: makeTweet('3001', u, {{ possibly_sensitive: false }}) }});
        addPost({{ id: '3002', tweet: makeTweet('3002', u, {{ possibly_sensitive: true }}) }});
        addPost({{ id: '3003', tweet: makeTweet('9999', USERS.sens) }}); }}""")
    await pg.wait_for_timeout(700)
    got = await ev(pg, NOTES)
    check('P1 author without account fields: no "no problems found"', got['3001'] == NONE, got['3001'])
    check('P2 author without account fields: the post\'s own flag still shows', got['3002'] == bad(PSENS), got['3002'])
    check('P3 only another post\'s data in reach: nothing', got['3003'] == NONE, got['3003'])
    # past the 20 quick tries (8 s), then the fields arrive without any other change on the page
    await pg.wait_for_timeout(9500)
    timers = await ev(pg, """() => new Promise((done) => { const real = window.setTimeout; let n = 0; window.setTimeout = (...a) => (n++, real(...a));
        const tick = setInterval(() => document.body.append(document.createElement('i')), 20); real(() => { clearInterval(tick); window.setTimeout = real; done(n); }, 1000); })""")
    check('P4 waiting for data starts one timer, not one per change and post', timers <= 3, timers)
    await ev(pg, "() => { Object.assign(records['U-part'], window.__full); }")
    await pg.wait_for_timeout(3600)
    got = await ev(pg, NOTES)
    check('P5 account fields that arrive late (after 10 s) still show', got['3001'] == bad(FLAG, 'account withheld in de'), got['3001'])
    check('P6 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

async def two_tabs(p):
    b, a, st = await setup(p, 'new', '/home')
    c = await a.context.new_page()
    await goto(c, 'https://x.com/home')
    menu = "() => window.__menu.find((m) => m.name === 'settings').fn()"
    await ev(a, menu)
    await ev(a, "() => { const real = window.GM_setValue; window.__saves = 0; window.GM_setValue = (...v) => (window.__saves++, real(...v)); }")
    await a.click('.xshadow-overlay input[data-key=postsOthers]')
    check('T1 one click saves once', await ev(a, 'window.__saves') == 1, await ev(a, 'window.__saves'))
    await ev(c, menu)
    await c.wait_for_timeout(300)
    shown = await ev(c, "() => document.querySelector('.xshadow-overlay input[data-key=postsOthers]').checked")
    got = await ev(c, NOTES)
    check('T2 a tab opened before shows the other tab\'s change when its panel opens, and applies it', shown and got['1002'] == bad(FLAG), (shown, got['1002']))
    await c.click('.xshadow-overlay input[data-key=profileClean]')
    stored = await ev(c, "() => JSON.parse(localStorage.getItem('gm:settings'))")
    check('T3 its next change keeps the other tab\'s', stored == {**DEFAULTS, 'postsOthers': True, 'profileClean': True}, stored)
    await b.close()

async def setup_count(pg):
    """notices a single copy gives on the new layout's home page: one per post that has data"""
    return len([1 for v in (await ev(pg, NOTES)).values() if v[0] == 1])

async def main():
    async with async_playwright() as p:
        for layout in ('new', 'old'):
            await layout_checks(p, layout)
            await places(p, layout)
        for part in (migration, partial_data, settings, report, two_tabs, second_copy):
            await part(p)
    failed = [n for n, ok in R if not ok]
    print(f'\n{len(R) - len(failed)}/{len(R)} passed' + (''.join('\n  FAIL ' + n for n in failed)))
    sys.exit(1 if failed else 0)

if __name__ == '__main__':
    asyncio.run(main())

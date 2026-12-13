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

def expected(layout):
    e = {
        '1001': OK, '1002': bad(FLAG), '1003': bad(MEDIA), '1004': bad(OFFENSIVE), '1005': bad('account withheld in de, tr'),
        '1006': bad(LIMITED), '1007': bad(PSENS), '1008': bad(AGE), '1011': NONE, '1012': NONE, '1014': OK,
        '1013': bad(FLAG, 'account withheld in fr', LIMITED, PSENS),
    }
    if layout == 'old':
        e.update({'1009': bad(AGE), '1010': OK})
    else:
        e.update({'1009': OK, '1010': OK, '1015': bad(FLAG)})
    return e

# ── layouts ──────────────────────────────────────────────────────────────────
async def layout_checks(p, layout):
    T = 'N' if layout == 'new' else 'O'
    b, pg, st = await setup(p, layout)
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
    check(f'{T}12 every post checked: nothing left out, nothing doubled', got == want, {k: v for k, v in got.items() if want.get(k) != v})

    where = await ev(pg, """() => { const n = document.querySelector('#t1002 .xshadow-note');
      return [n.previousElementSibling?.dataset.testid ?? null, n.nextElementSibling?.getAttribute('role'), n.closest('article').id]; }""")
    # old: right after the post's own text; x-web (no stable text selector): right before the action bar
    check(f'{T}13 notice sits under the post text', where == (['tweetText', None, 't1002'] if layout == 'old' else [None, 'group', 't1002']), where)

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
    b, pg, st = await setup(p, layout, path_ok)
    got = await ev(pg, PROFILE)
    below = 'profile' if layout == 'old' else 'stats'
    check(f'{T}17 profile: green notice under the header', got == [1, 'ok', ['no problems found'], below], got)
    await b.close()
    flagged = '/flagged' if layout == 'old' else '/nasa'
    b, pg, st = await setup(p, layout, flagged, '?flag=1')
    got = await ev(pg, PROFILE)
    lines = [FLAG, 'account withheld in de'] if layout == 'old' else [FLAG]
    check(f'{T}18 profile: flagged account shows its problems', got == [1, 'bad', lines, below], got)
    await b.close()
    if layout == 'new':
        b, pg, st = await setup(p, layout, '/carol')
        got = await ev(pg, PROFILE)
        check(f'{T}19 profile: account found in the store by its screen name when no fragment is on the way up', got == [1, 'bad', [FLAG], 'stats'], got)
        await b.close()
    else:
        b, pg, st = await setup(p, layout, '/stale')
        got = await ev(pg, PROFILE)
        check(f'{T}19 profile: props of another account (stale after navigation) are not shown', got[0] == 0, got)
        await b.close()
    b, pg, st = await setup(p, layout, '/home')
    got = await ev(pg, PROFILE)
    check(f'{T}20 no profile notice on the home timeline', got[0] == 0, got)
    check(f'{T}21 no page errors on profiles', not st['errs'], st['errs'][:2])
    await b.close()

async def options(p, layout):
    T = 'N' if layout == 'new' else 'O'
    b, pg, st = await setup(p, layout, '/nasa', '?' + cfg(posts=True, profile=True, onlyProblems=True))
    got = await ev(pg, NOTES)
    prof = await ev(pg, PROFILE)
    greens = [k for k, v in got.items() if v[1] == 'ok']
    reds = [k for k, v in got.items() if v[1] == 'bad']
    check(f'{T}22 only when there is a problem: no green notice, red ones stay, also on the profile', not greens and len(reds) >= 8 and prof[0] == 0, (greens, len(reds), prof))
    await b.close()
    b, pg, st = await setup(p, layout, '/nasa', '?' + cfg(posts=False, profile=True, onlyProblems=False))
    got, prof = await ev(pg, NOTES), await ev(pg, PROFILE)
    check(f'{T}23 posts off: no notice under posts, profile still shown', all(v[0] == 0 for v in got.values()) and prof[0] == 1, (prof,))
    await b.close()
    b, pg, st = await setup(p, layout, '/nasa', '?' + cfg(posts=True, profile=False, onlyProblems=False))
    got, prof = await ev(pg, NOTES), await ev(pg, PROFILE)
    check(f'{T}24 profile off: no profile notice, posts still shown', prof[0] == 0 and got['1002'] == bad(FLAG), (prof, got.get('1002')))
    check(f'{T}25 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

# ── settings ─────────────────────────────────────────────────────────────────
async def settings(p):
    b, pg, st = await setup(p, 'new')
    panel = """() => { const o = document.querySelector('.xshadow-overlay'); if (!o) return null;
        const v = [...o.querySelectorAll('input')].map((i) => i.checked);
        return { posts: v[0], profile: v[1], onlyProblems: v[2],
                 dark: o.firstElementChild.classList.contains('xshadow-dark'), version: o.querySelector('.xshadow-version').textContent,
                 scheme: getComputedStyle(o.firstElementChild).colorScheme }; }"""
    async def open_panel():
        await ev(pg, "() => window.__menu.find((m) => m.name === 'settings').fn()")
        return await ev(pg, panel)
    names = await ev(pg, '() => window.__menu.map((m) => m.name)')
    check('S1 settings: one menu command, "settings"', names == ['settings'], names)
    got = await open_panel()
    defaults = {'posts': True, 'profile': True, 'onlyProblems': False}
    check('S2 settings: shows the defaults', got and {k: got[k] for k in defaults} == defaults, got)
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
    await pg.click('.xshadow-overlay .xshadow-row:has-text("only when") input')
    await pg.wait_for_timeout(200)
    stored = await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")
    got = await ev(pg, NOTES)
    check('S7 settings: changes save as they are made', stored == {**defaults, 'onlyProblems': True}, stored)
    check('S8 settings: and act at once (green notices gone, red ones stay)', not [k for k, v in got.items() if v[1] == 'ok'] and got['1002'] == bad(FLAG), {k: v[1] for k, v in got.items()})
    await pg.click('.xshadow-overlay .xshadow-row:has-text("under each post") input')
    await pg.wait_for_timeout(200)
    got = await ev(pg, NOTES)
    check('S9 settings: posts off removes every post notice', all(v[0] == 0 for v in got.values()), got.get('1002'))
    await pg.click('.xshadow-overlay .xshadow-x'); await pg.wait_for_timeout(50)
    await goto(pg, 'https://x.com/home')
    got = await open_panel()
    check('S10 settings: kept after a reload', got and got['posts'] is False and got['onlyProblems'] is True, got)
    await pg.click('.xshadow-overlay .xshadow-reset')
    first = [await ev(pg, "() => document.querySelector('.xshadow-reset').textContent"), await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")]
    await pg.click('.xshadow-overlay .xshadow-reset')
    await pg.wait_for_timeout(300)
    got = await ev(pg, panel)
    stored = await ev(pg, "() => JSON.parse(localStorage.getItem('gm:settings'))")
    notes = await ev(pg, NOTES)
    check('S11 settings: reset asks once more, then refills the form, stores the defaults and notices are back',
          first == ['click again to reset', {**defaults, 'posts': False, 'onlyProblems': True}] and {k: got[k] for k in defaults} == defaults and stored == defaults and notes['1001'] == OK,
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

async def second_copy(p):
    b, pg, st = await setup(p, 'new', copies=2)
    menu = await ev(pg, '() => window.__menu.length')
    got = await ev(pg, "() => document.querySelectorAll('.xshadow-note').length")
    one = await setup_count(pg)
    check('C1 a second copy of the script stays inactive', menu == 1 and got == one, (menu, got, one))
    check('C2 second copy: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

async def setup_count(pg):
    """notices a single copy gives on the new layout's home page: one per post that has data"""
    return len([1 for v in (await ev(pg, NOTES)).values() if v[0] == 1])

async def main():
    async with async_playwright() as p:
        for layout in ('new', 'old'):
            await layout_checks(p, layout)
            await options(p, layout)
        for part in (settings, second_copy):
            await part(p)
    failed = [n for n, ok in R if not ok]
    print(f'\n{len(R) - len(failed)}/{len(R)} passed' + (''.join('\n  FAIL ' + n for n in failed)))
    sys.exit(1 if failed else 0)

if __name__ == '__main__':
    asyncio.run(main())

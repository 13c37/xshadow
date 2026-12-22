// ==UserScript==
// @name         xshadow
// @namespace    https://github.com/13c37/xshadow
// @version      0.4.1
// @description  see shadowban and sensitive flags on x (twitter) posts and profiles · old and new layout
// @author       13c37
// @license      MIT
// @homepageURL  https://github.com/13c37/xshadow
// @supportURL   https://github.com/13c37/xshadow/issues
// @downloadURL  https://raw.githubusercontent.com/13c37/xshadow/main/xshadow.user.js
// @updateURL    https://raw.githubusercontent.com/13c37/xshadow/main/xshadow.user.js
// @match        https://x.com/*
// @match        https://twitter.com/*
// @exclude      https://x.com/i/flow/*
// @grant        GM_addStyle
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @sandbox      JavaScript
// @inject-into  page
// @run-at       document-start
// @noframes
// ==/UserScript==

// a rewrite of the idea of shadowban scanner by robot-inventor (mit): https://github.com/Robot-Inventor/shadowban-scanner
// how the data is read on each layout: docs/detection.md

(() => {
  'use strict';

  // a second copy (installed twice, or in two managers) would add every notice twice
  // (a flag on the page's window: at document-start there is no <html> element yet)
  if (unsafeWindow.xshadowLoaded) return;
  unsafeWindow.xshadowLoaded = true;

  // ── settings ─────────────────────────────────────────────────────────────
  // per place (posts, profiles): your own, other people's, and whether to also show "no problems found"
  const DEFAULTS = {
    postsOwn: false, postsOthers: false, postsClean: false,
    profileOwn: true, profileOthers: true, profileClean: false,
  };

  /** stored settings -> current ones; unknown or missing keys take the defaults, the 0.1 keys (posts, profile, onlyProblems) are carried over */
  function migrate(stored) {
    const old = stored && typeof stored === 'object' ? stored : {};
    const out = { ...DEFAULTS };
    for (const key of Object.keys(DEFAULTS)) if (typeof old[key] === 'boolean') out[key] = old[key];
    const legacy = (keys, value) => { for (const key of keys) if (typeof old[key] !== 'boolean') out[key] = value; };
    if (old.posts === false) legacy(['postsOwn', 'postsOthers'], false);
    if (old.profile === false) legacy(['profileOwn', 'profileOthers'], false);
    if (old.onlyProblems === true) legacy(['postsClean', 'profileClean'], false);
    return out;
  }
  const stored = GM_getValue('settings', {});
  const settings = migrate(stored);
  if (stored && typeof stored === 'object' && ['posts', 'profile', 'onlyProblems'].some((key) => key in stored)) GM_setValue('settings', { ...settings });

  // x's own monthly report on the labels it put on your account and posts (spam and more); x shows everyone only their own
  const REPORT_URL = 'https://x.com/i/under_the_hood';

  /** [section, [[key, label, control, hint?]]]; control: 'switch', or 'link' (the key is its address) */
  const FIELDS = [
    ['posts', [
      ['postsOwn', 'your own posts', 'switch'],
      ['postsOthers', 'other people\'s posts', 'switch'],
      ['postsClean', 'also when there\'s no problem', 'switch', 'off: a post shows the notice only when a problem was found'],
    ]],
    ['profiles', [
      ['profileOwn', 'your own profile', 'switch'],
      ['profileOthers', 'other people\'s profiles', 'switch'],
      ['profileClean', 'also when there\'s no problem', 'switch', 'off: a profile shows the notice only when a problem was found'],
      [REPORT_URL, 'x\'s own report on your account', 'link', 'last month\'s labels that this script can\'t see, such as spam. x wants 10 posts last month and an account at least a year old'],
    ]],
  ];

  function h(tag, props, ...children) {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...children.filter(Boolean));
    return el;
  }

  // ── reading what x's client knows ────────────────────────────────────────
  const isObj = (v) => v !== null && typeof v === 'object';
  const guard = (fn) => { try { return fn(); } catch { return null; } };

  function expando(el, prefix) {
    for (const name of Object.getOwnPropertyNames(el)) if (name.startsWith(prefix)) return el[name];
    return null;
  }
  const propsOf = (el) => expando(el, '__reactProps$');
  const fiberOf = (el) => expando(el, '__reactFiber$');

  const isNewClient = () => !document.getElementById('react-root');

  /** a plain user object, whatever the layout: only the fields the rules use */
  function userFrom(raw) {
    if (!isObj(raw) || typeof raw.screen_name !== 'string') return null;
    return {
      screen_name: raw.screen_name,
      possibly_sensitive: raw.possibly_sensitive === true,
      has_graduated_access: raw.has_graduated_access,
      profile_interstitial_type: typeof raw.profile_interstitial_type === 'string' ? raw.profile_interstitial_type : '',
      withheld_in_countries: Array.isArray(raw.withheld_in_countries) ? raw.withheld_in_countries.filter((c) => typeof c === 'string') : [],
    };
  }

  // old client: react props on the dom nodes (the original's way, plus a bounded search in case the path moves) ───────
  const SKIP_KEYS = new Set(['_owner', '_store', 'ref', '$$typeof', 'return', 'child', 'sibling', 'alternate', 'stateNode']);

  /** first object under `root` (breadth first, bounded) that `test` accepts; props trees can hold whole fibers */
  function search(root, test, maxDepth = 6, maxNodes = 800) {
    const seen = new Set();
    let level = [root];
    let nodes = 0;
    for (let depth = 0; depth <= maxDepth && level.length; depth++) {
      const next = [];
      for (const node of level) {
        if (!isObj(node) || seen.has(node) || ++nodes > maxNodes) continue;
        seen.add(node);
        if (test(node)) return node;
        for (const key of Object.keys(node)) if (!SKIP_KEYS.has(key)) next.push(node[key]);
      }
      level = next;
    }
    return null;
  }

  const isOldUser = (o) => isObj(o) && !Array.isArray(o) && typeof o.screen_name === 'string' && ('possibly_sensitive' in o || 'profile_interstitial_type' in o || 'has_graduated_access' in o);
  const isOldTweet = (o) => !Array.isArray(o) && isOldUser(o.user);

  function oldTweet(article) {
    const bar = article.querySelector('div[role="group"][id]');
    const known = bar && propsOf(bar)?.children?.[1]?.props?.retweetWithCommentLink?.state?.quotedStatus;
    // on the known path the shape is certain, and x leaves possibly_sensitive out when it is false
    if (isObj(known) && 'user' in known) return known;
    // fallback: props of the bar, its ancestors up to the article, then the article's own wrappers
    const els = [];
    for (let el = bar; el && article.contains(el); el = el.parentElement) els.push(el);
    els.push(...article.querySelectorAll(':scope > *, :scope > * > *'));
    for (const el of els) {
      const props = propsOf(el);
      const found = props && search(props, isOldTweet);
      if (found) return found;
    }
    return null;
  }

  /** on a post's page: the section x sorted this reply into (HighQuality, LowQuality, AbusiveQuality), '' if it says none */
  function oldReplySection(article) {
    for (let el = article.parentElement, i = 0; el && i < 4; el = el.parentElement, i++) {
      const section = propsOf(el)?.children?.props?.entry?.itemMetadata?.clientEventInfo?.details?.conversationDetails?.conversationSection;
      if (typeof section === 'string') return section;
    }
    return '';
  }

  function readOldPost(article) {
    const tweet = oldTweet(article);
    const user = tweet && userFrom(tweet.user);
    if (!user) return null;
    return {
      user,
      known: true, // x leaves out fields that are false here
      tweet: {
        possibly_sensitive: tweet.possibly_sensitive === true,
        possibly_sensitive_editable: tweet.possibly_sensitive_editable,
        // the original also counts a blurred image interstitial as age restriction
        blurred: typeof tweet.mediaVisibilityResults?.blurred_image_interstitial?.opacity === 'number',
        section: oldReplySection(article),
      },
    };
  }

  function oldProfileUser(el) {
    // like twi-ext: the fiber's props, then the dom node's react props
    const fiber = fiberOf(el);
    for (const props of [fiber?.pendingProps, fiber?.memoizedProps, propsOf(el)]) {
      const known = props?.children?.[0]?.props?.children?.[1]?.props?.user;
      if (isObj(known) && userFrom(known)) return known;
    }
    for (let node = el, i = 0; node && i < 6; node = node.parentElement, i++) {
      const props = propsOf(node);
      const found = props && search(props, isOldUser, 5);
      if (found) return found;
    }
    return null;
  }

  // new client (x-web): posts are relay fragment refs; the data lives in the relay store ─────────────────────────────
  function fiberChain(el) {
    const chain = [];
    for (let fiber = fiberOf(el), i = 0; isObj(fiber) && i < 400; fiber = fiber.return, i++) chain.push(fiber);
    return chain;
  }

  /** the relay record source: a context value on the way up that has environment.getStore (or is the environment) */
  function readerFrom(chain) {
    for (const fiber of chain) {
      let ctx = fiber.dependencies?.firstContext;
      for (let n = 0; isObj(ctx) && n < 64; ctx = ctx.next, n++) {
        const value = ctx.memoizedValue;
        const env = typeof value?.environment?.getStore === 'function' ? value.environment : typeof value?.getStore === 'function' ? value : null;
        const source = env && guard(() => env.getStore().getSource());
        if (source && typeof source.get === 'function') return { get: (id) => guard(() => source.get(id)) ?? null, source };
      }
    }
    return null;
  }

  /** a field of a record; relay may store fields with arguments as `name(arg:...)` */
  function val(rec, name) {
    if (!isObj(rec)) return undefined;
    if (name in rec) return rec[name];
    for (const key of Object.keys(rec)) if (key.startsWith(`${name}(`)) return rec[key];
    return undefined;
  }
  /** follow a {__ref: id} link (or take an inline object) */
  function deref(read, value) {
    if (!isObj(value)) return null;
    return typeof value.__ref === 'string' ? read.get(value.__ref) : value;
  }
  const link = (read, rec, name) => deref(read, val(rec, name));

  /** a field on the record itself, else on the records it links to by name (`via`), else (any) on any linked record */
  function pick(read, rec, name, { via = [], any = false } = {}) {
    let v = val(rec, name);
    if (v !== undefined) return v;
    const linked = via.map((l) => link(read, rec, l));
    if (any && isObj(rec)) for (const key of Object.keys(rec)) if (isObj(rec[key]) && typeof rec[key].__ref === 'string') linked.push(read.get(rec[key].__ref));
    for (const other of linked) {
      v = val(other, name);
      if (v !== undefined) return v;
    }
    return undefined;
  }

  function newUser(read, rec) {
    if (!isObj(rec)) return null;
    return userFrom({
      screen_name: pick(read, rec, 'screen_name', { via: ['core', 'legacy'] }),
      possibly_sensitive: pick(read, rec, 'possibly_sensitive', { via: ['legacy'] }),
      has_graduated_access: pick(read, rec, 'has_graduated_access', { via: ['legacy'] }),
      profile_interstitial_type: pick(read, rec, 'profile_interstitial_type', { via: ['profile_metadata'], any: true }),
      withheld_in_countries: pick(read, rec, 'withheld_in_countries', { via: ['legacy'], any: true }),
    });
  }

  /** the post's status id, from its own time link or the [data-href] wrapper (an article of a repost can see two tweets) */
  function ownStatusId(article) {
    const own = [...article.querySelectorAll('a[href*="/status/"]')].filter((a) => a.closest('article') === article);
    const a = own.find((l) => l.querySelector('time')) || own[0];
    const m = /\/status\/(\d+)/.exec(a?.getAttribute('href') || article.closest('[data-href]')?.getAttribute('data-href') || '');
    return m ? m[1] : '';
  }

  /** like oldReplySection: the nearest timeline item on the way up that has a section */
  function newReplySection(read, chain) {
    for (const fiber of chain) {
      const id = fiber.memoizedProps?.item?.__id;
      const info = typeof id === 'string' && link(read, read.get(id), 'client_event_info');
      const section = info && val(link(read, link(read, info, 'details'), 'conversation_details'), 'conversation_section');
      if (typeof section === 'string') return section;
    }
    return '';
  }

  function readNewPost(article) {
    const chain = fiberChain(article);
    const read = readerFrom(chain);
    if (!read) return null;
    const records = [];
    for (const fiber of chain) {
      for (const props of [fiber.memoizedProps, fiber.pendingProps]) {
        const id = props?.tweet?.__id;
        const rec = typeof id === 'string' ? read.get(id) : null;
        if (isObj(rec) && typeof rec.rest_id === 'string' && (rec.__typename === undefined || rec.__typename === 'Tweet')) records.push(rec);
      }
    }
    const want = ownStatusId(article);
    // another post's data is no answer for this one
    const tweet = want ? records.find((r) => r.rest_id === want) : records[0];
    if (!tweet) return null;
    const author = link(read, link(read, link(read, tweet, 'core'), 'user_results'), 'result');
    const user = newUser(read, author);
    if (!user) return null;
    return {
      user,
      known: !!fullUser(read, author),
      tweet: {
        possibly_sensitive: pick(read, tweet, 'possibly_sensitive', { via: ['legacy'] }) === true,
        // not seen in the new client's store (dec 2026): then age restriction can't be told
        possibly_sensitive_editable: pick(read, tweet, 'possibly_sensitive_editable', { via: ['legacy'] }),
        blurred: false,
        section: newReplySection(read, chain),
      },
    };
  }

  function readNewProfile(heading, name) {
    const chain = fiberChain(heading);
    const read = readerFrom(chain);
    if (!read) return null;
    for (const fiber of chain) {
      const id = fiber.memoizedProps?.user?.__id ?? fiber.pendingProps?.user?.__id;
      const user = typeof id === 'string' && fullUser(read, read.get(id));
      if (user && user.screen_name.toLowerCase() === name) return user;
    }
    // no fragment on the way up: look the account up in the store by its screen name
    const ids = guard(() => read.source.getRecordIDs?.());
    for (const id of ids ?? []) {
      const rec = read.get(id);
      if (rec?.__typename !== 'User') continue;
      const user = fullUser(read, rec);
      if (user && user.screen_name.toLowerCase() === name) return user;
    }
    return null;
  }

  /** a user, only once the store has the account fields: a timeline author's record lacks them, which is no data, not clean */
  function fullUser(read, rec) {
    if (!isObj(rec) || typeof pick(read, rec, 'possibly_sensitive', { via: ['legacy'] }) !== 'boolean') return null;
    return newUser(read, rec);
  }

  // ── rules (shadowban scanner's) ──────────────────────────────────────────
  const INTERSTITIALS = { sensitive_media: 'profile marked as sensitive media', offensive_profile_content: 'profile marked as offensive' };
  const LOW_SECTIONS = { LowQuality: 'reply ranked low by x (probable spam)', AbusiveQuality: 'reply ranked low by x (possibly offensive)' };

  /** list of problems; empty = none found */
  function analyze({ user, tweet }) {
    const problems = [];
    if (user.possibly_sensitive) problems.push('account flagged as sensitive (possible shadowban)');
    const interstitial = user.profile_interstitial_type;
    if (interstitial) problems.push(INTERSTITIALS[interstitial] || `profile behind a warning by x (${interstitial.replaceAll('_', ' ')})`);
    if (user.withheld_in_countries.length) problems.push(`account withheld in ${user.withheld_in_countries.join(', ')}`);
    if (user.has_graduated_access === false) problems.push('new or limited account');
    if (tweet) {
      const restricted = (tweet.possibly_sensitive && tweet.possibly_sensitive_editable === false) || tweet.blurred;
      if (restricted) problems.push('post age restricted');
      else if (tweet.possibly_sensitive) problems.push('post marked as sensitive');
      if (LOW_SECTIONS[tweet.section]) problems.push(LOW_SECTIONS[tweet.section]);
    }
    return problems;
  }

  // ── notices ──────────────────────────────────────────────────────────────
  function makeNote(problems, extra, own) {
    const bad = problems.length > 0;
    const note = h('div', { className: 'xshadow-note', role: 'note', title: 'xshadow: based on what x sends to your browser. account checks can be wrong either way.' },
      h('span', { className: 'xshadow-dot' }),
      // a profile's notice is one line under the handle (like a ban line on a game profile), a post's one line per problem
      h('div', {}, ...(bad ? (extra?.profile ? [problems.join(' · ')] : problems) : ['no problems found']).map((text) => h('div', { textContent: text }))));
    if (own) note.lastElementChild.lastElementChild.append(' · ', h('a', { href: REPORT_URL, textContent: 'x\'s own report', target: '_blank', rel: 'noopener' }));
    note.dataset.state = bad ? 'bad' : 'ok';
    Object.assign(note.dataset, extra);
    return note;
  }

  /**
   * whether a place shows its notice: its own / others switch, then the "no problem" switch. a flagged own account makes
   * every own post and profile a problem case (the account problems are part of them), so those always show
   */
  function shown(kind, name, problems) {
    const own = !!viewer && name.toLowerCase() === viewer;
    if (!settings[kind + (own ? 'Own' : 'Others')]) return false;
    return problems.length > 0 || settings[kind + 'Clean'];
  }

  // posts: once per post (WeakMap by article, keyed by status id so a recycled article is redone)
  let posts = new WeakMap();
  const QUICK_TRIES = 20;
  const RETRY_MS = 400;
  const SLOW_RETRY_MS = 3000; // after the quick tries: the data can still come much later, or never

  let retryTimer;
  let retryAt = 0;
  /** scan again in `ms`; one timer for all posts and the profile, the earliest wins */
  function retryIn(ms) {
    const at = Date.now() + ms;
    if (retryAt && retryAt <= at) return;
    clearTimeout(retryTimer);
    retryAt = at;
    retryTimer = setTimeout(() => { retryAt = 0; queueScan(); }, ms);
  }
  const pause = (st) => (st.tries < QUICK_TRIES ? RETRY_MS : SLOW_RETRY_MS);

  /** one read attempt per pause: a scan runs on every dom change */
  function attempt(st) {
    const wait = pause(st) - (Date.now() - (st.last || 0));
    if (wait > 0) return retryIn(wait), false;
    st.tries++;
    st.last = Date.now();
    return true;
  }

  function postAnchor(article) {
    if (!isNewClient()) {
      const text = [...article.querySelectorAll('[data-testid="tweetText"]')].find((t) => !t.closest('[role="link"]'));
      if (text) return [text, 'after'];
    }
    // x-web makes the bar a role=group only once the post has a reply, repost or like: go by its buttons
    const button = [...article.querySelectorAll('[data-engagement-action="reply"], [data-engagement-action="like"], [data-testid="reply"], [data-testid="like"]')].find((b) => b.closest('article') === article);
    const group = button?.closest('[role="group"]');
    const bar = group && article.contains(group) ? group : button?.parentElement;
    return bar ? [bar, 'before'] : null;
  }

  function processPost(article) {
    let st = posts.get(article);
    const id = ownStatusId(article);
    if (!st || st.id !== id) {
      st?.note?.remove();
      posts.set(article, (st = { id, tries: 0, note: null, problems: null, author: '' }));
    }
    if (st.note?.isConnected && article.contains(st.note)) return;
    if (!st.problems) {
      if (!attempt(st)) return;
      const data = guard(() => (isNewClient() ? readNewPost(article) : readOldPost(article)));
      const problems = data ? analyze(data) : [];
      // a flag counts as soon as it is seen, "no problem" only once the account fields are there
      if (!problems.length && !data?.known) return retryIn(pause(st));
      st.problems = problems;
      st.author = data.user.screen_name;
    }
    if (!shown('posts', st.author, st.problems)) return;
    const anchor = postAnchor(article);
    if (!anchor) return;
    st.note = makeNote(st.problems);
    anchor[0][anchor[1] === 'after' ? 'after' : 'before'](st.note);
  }

  // profile: one notice per account
  const RESERVED = new Set(['home', 'explore', 'notifications', 'messages', 'i', 'settings', 'search', 'compose', 'tos', 'privacy', 'login', 'logout', 'signup', 'jobs', 'communities']);
  let profile = { name: '', tries: 0, note: null, problems: null };

  function profileTarget(name) {
    if (isNewClient()) {
      // the header is the nearest box around this account's following link that has the name heading; nothing until both
      // are there (on the way from another page, that page's h1 and the half-drawn profile are still in the dom)
      const following = [...document.querySelectorAll('main a[href]')].find((a) => a.getAttribute('href').toLowerCase() === `/${name}/following`);
      let heading = null;
      for (let box = following?.parentElement, i = 0; box && box.tagName !== 'MAIN' && !heading && i < 12; box = box.parentElement, i++) heading = box.querySelector('h1');
      if (!heading) return null;
      // under the @handle line; the stats row if x drew no handle
      const header = heading.closest('div')?.parentElement || following.parentElement;
      const handle = [...header.querySelectorAll('span')].find((el) => !el.children.length && el.textContent.trim().toLowerCase() === `@${name}`);
      return { el: heading, read: () => readNewProfile(heading, name), at: handle?.parentElement || following.parentElement };
    }
    const names = [...document.querySelectorAll('[data-testid="UserName"]')].filter((el) => !el.closest('article, [data-testid="UserCell"]'));
    for (const el of names) {
      const raw = oldProfileUser(el);
      if (userFrom(raw)?.screen_name.toLowerCase() !== name) continue;
      return { el, read: () => userFrom(raw), at: el }; // under the name and @handle
    }
    return null;
  }

  function processProfile() {
    const m = /^\/([A-Za-z0-9_]{1,20})(?:\/(?:with_replies|reposts|highlights|media|articles|likes))?\/?$/.exec(location.pathname);
    const name = m && !RESERVED.has(m[1].toLowerCase()) ? m[1].toLowerCase() : '';
    if (profile.name !== name) {
      profile.note?.remove();
      profile = { name, tries: 0, note: null, problems: null };
    }
    if (!name || profile.note?.isConnected || (profile.problems && !shown('profile', name, profile.problems))) return;
    const target = profileTarget(name);
    if (!target) return;
    if (!profile.problems) {
      if (!attempt(profile)) return;
      const user = guard(target.read);
      if (!user) return retryIn(pause(profile));
      profile.problems = analyze({ user });
    }
    if (!shown('profile', name, profile.problems)) return;
    profile.note = makeNote(profile.problems, { profile: name }, name === viewer);
    target.at.after(profile.note);
  }

  // ── who is logged in ─────────────────────────────────────────────────────
  let viewer = ''; // lowercase screen name, '' while unknown (then every post and profile counts as someone else's)

  /** old client: the profile tab; new client: the profile link in the nav (aria-label "profile") */
  function viewerFromNav() {
    const old = document.querySelector('a[data-testid="AppTabBar_Profile_Link"]');
    const links = old ? [old] : [...document.querySelectorAll('nav a[href], header a[href]')].filter((a) => /profil/i.test(a.getAttribute('aria-label') || ''));
    for (const a of links) {
      const m = /^\/([A-Za-z0-9_]{1,20})\/?$/.exec(a.getAttribute('href') || '');
      if (m && !RESERVED.has(m[1].toLowerCase())) return m[1].toLowerCase();
    }
    return '';
  }

  /** the user a record leads to (links followed a few steps: user_results -> result, ...) */
  function linkedUser(read, rec) {
    const seen = new Set([rec]);
    let level = [rec];
    for (let depth = 0; depth < 4 && level.length; depth++) {
      const next = [];
      for (const r of level) {
        for (const key of Object.keys(r)) {
          const target = isObj(r[key]) && !Array.isArray(r[key]) ? deref(read, r[key]) : null;
          if (!isObj(target) || seen.has(target)) continue;
          seen.add(target);
          if (target.__typename === 'User') { const user = newUser(read, target); if (user) return user; }
          next.push(target);
        }
      }
      level = next;
    }
    return null;
  }

  /** new client: the relay store's Viewer record links to the logged-in User */
  function viewerFromStore() {
    for (const el of [document.querySelector('nav'), document.querySelector('main'), document.querySelector('article'), document.body]) {
      const read = el && readerFrom(fiberChain(el));
      if (!read) continue;
      for (const id of guard(() => read.source.getRecordIDs?.()) ?? []) {
        const rec = read.get(id);
        const user = rec?.__typename === 'Viewer' && linkedUser(read, rec);
        if (user) return user.screen_name.toLowerCase();
      }
      return '';
    }
    return '';
  }

  let viewerAt = 0;
  let viewerTries = 0;
  /** looks for the viewer until found (throttled); true when found just now */
  function lookupViewer() {
    if (viewer || Date.now() - viewerAt < (viewerTries < 12 ? 500 : 5000)) return false;
    viewerAt = Date.now();
    viewerTries++;
    viewer = guard(() => viewerFromNav() || viewerFromStore()) || '';
    if (!viewer && viewerTries < 12) setTimeout(queueScan, 600);
    return !!viewer;
  }

  // ── scan ─────────────────────────────────────────────────────────────────
  let queued = false;
  function queueScan() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(scan);
  }

  function scan() {
    queued = false;
    if (lookupViewer()) return refresh(); // own and other people's places differ: redo them
    if (settings.postsOwn || settings.postsOthers) {
      for (const article of document.querySelectorAll('article')) {
        if (article.parentElement?.closest('article')) continue;
        try { processPost(article); } catch (err) { console.warn('[xshadow]', err); }
      }
    }
    if (settings.profileOwn || settings.profileOthers) {
      try { processProfile(); } catch (err) { console.warn('[xshadow]', err); }
    }
  }

  /** settings changed: drop every notice and read again */
  function refresh() {
    for (const note of document.querySelectorAll('.xshadow-note')) note.remove();
    posts = new WeakMap();
    profile = { name: '', tries: 0, note: null, problems: null };
    queueScan();
  }

  new MutationObserver(queueScan).observe(document, { childList: true, subtree: true });

  // ── settings panel ───────────────────────────────────────────────────────
  function isDark() {
    const theme = document.documentElement.dataset.theme;
    if (theme) return theme !== 'light';
    const [r, g, b] = (getComputedStyle(document.body).backgroundColor.match(/\d+/g) || [255, 255, 255]).map(Number);
    return r + g + b < 384;
  }

  // shared with the author's other userscripts (xembed, xsave, ...): opening one settings panel closes the others
  const PANEL_EVENT = '13c37:settings-open';
  let announcing = false;

  function openSettings() {
    if (document.querySelector('.xshadow-overlay')) return;
    announcing = true;
    document.dispatchEvent(new CustomEvent(PANEL_EVENT));
    announcing = false;
    // another tab may have saved since this page loaded: take its values over first, or the next change here would undo them
    const before = JSON.stringify(settings);
    Object.assign(settings, migrate(GM_getValue('settings', {})));
    if (JSON.stringify(settings) !== before) refresh();
    const inputs = {};
    const row = ([key, label, control, hint]) => {
      const text = h('span', { textContent: label }, hint && h('small', { textContent: hint }));
      if (control === 'link') return h('a', { className: 'xshadow-row', href: key, target: '_blank', rel: 'noopener' }, text, h('span', { className: 'xshadow-open', textContent: 'open' }));
      const input = h('input', { type: 'checkbox', role: 'switch', className: 'xshadow-switch' });
      input.dataset.key = key;
      inputs[key] = input;
      return h('label', { className: 'xshadow-row' }, text, input);
    };
    const fill = (values) => {
      for (const [key, input] of Object.entries(inputs)) input.checked = values[key];
    };
    // changes save as they are made (switches act at once); see 13c37/xtweaks docs/settings-panel.md
    let filling = true;
    const save = () => {
      if (filling) return;
      for (const [key, input] of Object.entries(inputs)) settings[key] = input.checked;
      GM_setValue('settings', { ...settings });
      refresh();
    };
    const close = () => {
      overlay.remove();
      theme.disconnect();
      clearTimeout(resetTimer);
      document.removeEventListener('keydown', onKey, true);
      document.removeEventListener(PANEL_EVENT, onOtherPanel);
    };
    const onOtherPanel = () => announcing || close();
    // keep tab inside the dialog
    const trapTab = (e) => {
      const all = [...panel.querySelectorAll('a[href], button, input, select')].filter((el) => !el.disabled && el.offsetParent);
      const first = all[0];
      const last = all[all.length - 1];
      const at = document.activeElement;
      if (e.shiftKey && (at === first || at === panel)) (e.preventDefault(), last.focus());
      else if (!e.shiftKey && at === last) (e.preventDefault(), first.focus());
    };
    const onKey = (e) => {
      if (e.key === 'Escape') (e.stopPropagation(), close());
      else if (e.key === 'Tab') trapTab(e);
    };
    // reset applies at once, so it asks twice
    let resetTimer;
    const resetLabel = 'reset to defaults';
    const reset = h('button', { type: 'button', textContent: resetLabel, className: 'xshadow-link xshadow-reset', onclick: () => {
      if (reset.textContent === resetLabel) {
        reset.textContent = 'click again to reset';
        resetTimer = setTimeout(() => (reset.textContent = resetLabel), 3000);
        return;
      }
      clearTimeout(resetTimer);
      reset.textContent = resetLabel;
      filling = true;
      fill(DEFAULTS);
      filling = false;
      save();
    } });
    const a = (href, textContent, title) => h('a', { href, textContent, title, target: '_blank', rel: 'noopener' });

    const panel = h('div', { className: `xshadow-panel${isDark() ? ' xshadow-dark' : ''}`, role: 'dialog', ariaModal: 'true', tabIndex: -1 },
      h('header', {},
        h('h2', { id: 'xshadow-title' }, a('https://github.com/13c37/xshadow', 'xshadow', 'xshadow on github'),
          h('span', { className: 'xshadow-version', textContent: `v${GM_info.script.version}` })),
        h('button', { type: 'button', className: 'xshadow-x', ariaLabel: 'close', title: 'close', onclick: close })),
      h('main', {}, ...FIELDS.map(([title, rows]) => h('section', {}, h('h3', { textContent: title }), ...rows.map(row)))),
      h('footer', {},
        h('div', { className: 'xshadow-credits' }, 'original idea: ',
          a('https://github.com/Robot-Inventor/shadowban-scanner', 'shadowban scanner', 'shadowban scanner on github'), ' by ',
          a('https://github.com/Robot-Inventor', 'robot-inventor', 'robot-inventor on github'), ' (mit)'),
        reset,
        h('span', { className: 'xshadow-by' }, 'maintained by ', a('https://github.com/13c37', '13c37', '13c37 on github'))));
    panel.setAttribute('aria-labelledby', 'xshadow-title');
    const overlay = h('div', { className: 'xshadow-overlay', onclick: (e) => { if (e.target === overlay) close(); } }, panel);
    // follow x's theme while the panel is open: new x sets <html data-theme>, old x the body background
    const theme = new MutationObserver(() => panel.classList.toggle('xshadow-dark', isDark()));
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    theme.observe(document.body, { attributes: true, attributeFilter: ['style'] });
    overlay.addEventListener('change', save);
    fill(settings);
    filling = false;
    document.addEventListener('keydown', onKey, true);
    document.addEventListener(PANEL_EVENT, onOtherPanel);
    document.body.append(overlay);
    panel.focus();
  }

  // ── settings entry in x's More menu ──────────────────────────────────────
  // one "Scripts" row above "Settings and privacy" for all of the author's x scripts (xtweaks docs/x-ui-rules.md, rule 10): a
  // copy of x's settings row, so it looks like x's own. a click closes x's menu and asks every script for its row
  // (13c37:settings-menu); each one that runs adds a button that opens its panel. one script: its panel opens at once.
  // the attribute names and the event are a contract between all of them; whichever script comes first adds the entry.
  // the same block is in every script.
  function navSettings(name, icon, open) {
    const EVENT = '13c37:settings-menu', ENTRY = 'data-13c37-settings', MENU = 'data-13c37-menu';
    // x's own icon-code
    const CODE = 'm10.85 10.5-3.11 3.42-1.48-1.34 1.89-2.08-1.89-2.08 1.48-1.34zM14.1 2.5q1.65-.02 2.7.06c.74.06 1.38.18 1.97.48a5 5 0 0 1 2.19 2.19c.3.6.42 1.23.48 1.96q.08 1.06.06 2.71v4.2q.02 1.65-.06 2.7a5 5 0 0 1-.48 1.97 5 5 0 0 1-2.19 2.19c-.6.3-1.23.42-1.96.48q-1.06.08-2.71.06H9.9q-1.65.02-2.7-.06a5 5 0 0 1-1.97-.48 5 5 0 0 1-2.19-2.19c-.3-.6-.42-1.23-.48-1.96q-.07-1.06-.06-2.71V9.9q-.02-1.65.06-2.7c.06-.74.18-1.38.48-1.97a5 5 0 0 1 2.19-2.19c.6-.3 1.23-.42 1.96-.48q1.06-.07 2.71-.06zm-4.2 2c-1.14 0-1.93 0-2.55.05-.6.05-.95.14-1.21.28a3 3 0 0 0-1.31 1.3 3 3 0 0 0-.28 1.22c-.05.62-.05 1.41-.05 2.55v4.2c0 1.14 0 1.93.05 2.55.05.6.14.95.28 1.21a3 3 0 0 0 1.3 1.31c.27.14.62.23 1.22.28.62.05 1.41.05 2.55.05h4.2c1.14 0 1.93 0 2.55-.05.6-.05.95-.14 1.21-.28a3 3 0 0 0 1.31-1.3c.14-.27.23-.62.28-1.22.05-.62.05-1.41.05-2.55V9.9c0-1.14 0-1.93-.05-2.55a3 3 0 0 0-.28-1.21 3 3 0 0 0-1.3-1.31 3 3 0 0 0-1.22-.28c-.62-.05-1.41-.05-2.55-.05z';
    // x-web's own menu values; the fallbacks are the old layout's look.
    // the nav rule hides the entry older versions of the scripts still add there
    const CSS = `
      nav [${ENTRY}] { display: none !important; }
      [${ENTRY}] { cursor: pointer; }
      [${ENTRY}]:hover, [${ENTRY}]:focus-visible { outline: 0; background-color: var(--x-hover-subtle, rgba(127, 127, 127, .15)); }
      .x13-list { --bg: #fff; --fg: #0f1419; --glow: rgba(101, 119, 134, .2) 0 0 15px, rgba(101, 119, 134, .15) 0 0 3px 1px;
        position: fixed; z-index: 2147483646; box-sizing: border-box; min-width: 180px; padding: 4px; border: .5px solid var(--x-border-normal, transparent);
        border-radius: calc(16px * var(--x-radius-m, 1)); background: var(--x-bg-modal, var(--bg)); color: var(--x-fg-primary, var(--fg)); box-shadow: var(--x-shadow-lg, var(--glow));
        font: 500 calc(15px * var(--x-font-scale, 1))/calc(20px * var(--x-font-scale, 1)) var(--x-font-sans, TwitterChirp, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif); }
      .x13-list.x13-dark { --bg: #000; --fg: #e7e9ea; --glow: rgba(255, 255, 255, .2) 0 0 15px, rgba(255, 255, 255, .15) 0 0 3px 1px; }
      .x13-list button { display: flex; align-items: center; gap: 12px; width: 100%; margin: 0; padding: 10px 12px; border: 0; border-radius: calc(16px * var(--x-radius-m, 1));
        background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
      .x13-list button:hover, .x13-list button:focus-visible { outline: 0; background: var(--x-hover-subtle, rgba(127, 127, 127, .15)); }
      .x13-list svg, .x13-list button:not(:has(svg))::before { content: ""; flex: none; width: 20px; height: 20px; }`;

    const dark = () => {
      const theme = document.documentElement.dataset.theme;
      if (theme) return theme !== 'light';
      const [r, g, b] = (getComputedStyle(document.body).backgroundColor.match(/\d+/g) || [255, 255, 255]).map(Number);
      return r + g + b < 384;
    };
    const stop = (e) => (e.preventDefault(), e.stopPropagation());
    const draw = (svg, d) => {
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', d);
      path.setAttribute('fill-rule', 'evenodd');
      svg.setAttribute('viewBox', '0 0 24 24');
      svg.setAttribute('fill', 'currentColor');
      svg.setAttribute('aria-hidden', 'true');
      svg.replaceChildren(path);
      return svg;
    };

    // x's menu fades out and hands the focus back to More: once it's gone, return it to what we opened
    const keepFocus = (menu) => {
      const ours = document.activeElement;
      if (ours === document.body || menu.contains(ours)) return;
      const gone = new MutationObserver(() => {
        if (menu.isConnected) return;
        gone.disconnect();
        requestAnimationFrame(() => ours.isConnected && !ours.closest('body > *').contains(document.activeElement) && ours.focus());
      });
      gone.observe(document.body, { childList: true, subtree: true });
    };

    const openList = (box) => {
      document.querySelector(`[${MENU}]`)?.remove();
      const list = document.createElement('div');
      list.className = `x13-list${dark() ? ' x13-dark' : ''}`;
      list.setAttribute('role', 'menu');
      list.setAttribute('aria-label', 'Scripts');
      list.setAttribute(MENU, '');
      document.body.append(list);
      // every script of the set adds its row now
      document.dispatchEvent(new CustomEvent(EVENT));
      const rows = [...list.children].sort((a, b) => a.textContent.localeCompare(b.textContent));
      if (rows.length < 2) {
        list.remove();
        return rows[0]?.click();
      }
      list.append(...rows);
      // where x's menu was, growing up from the same corner
      list.style.left = `${box.left}px`;
      list.style.bottom = `${innerHeight - box.bottom}px`;
      const close = (e) => {
        if (e.type === 'pointerdown' && list.contains(e.target)) return;
        if (e.type === 'keydown') {
          const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
          if (step) return stop(e), rows.at((rows.indexOf(document.activeElement) + step) % rows.length).focus();
          if (e.key !== 'Escape') return;
        }
        list.remove();
      };
      const off = new MutationObserver(() => {
        if (list.isConnected) return;
        off.disconnect();
        document.removeEventListener('pointerdown', close, true);
        document.removeEventListener('keydown', close, true);
        window.removeEventListener('resize', close);
      });
      off.observe(document.body, { childList: true });
      document.addEventListener('pointerdown', close, true);
      document.addEventListener('keydown', close, true);
      window.addEventListener('resize', close);
      rows[0].focus();
    };

    const addEntry = () => {
      const settings = document.querySelector('[role="menu"] a[role="menuitem"][href="/settings"]');
      const menu = settings?.closest('[role="menu"]');
      if (!menu || menu.querySelector(`[${ENTRY}]`)) return;
      // x-web wraps every row in a div of its own, the old layout doesn't
      const wrapped = settings.parentElement.children.length === 1;
      const row = wrapped ? settings.parentElement : settings;
      const copy = row.cloneNode(true);
      const entry = wrapped ? copy.firstElementChild : copy;
      for (const el of [copy, ...copy.querySelectorAll('*')]) for (const attr of ['id', 'data-testid', 'href']) el.removeAttribute(attr);
      entry.setAttribute(ENTRY, '');
      // x's hover style wants it; x sets it itself on its own rows
      entry.setAttribute('data-highlighted', '');
      entry.tabIndex = -1;
      entry.title = 'settings of the 13c37 scripts';
      // x's own svg element with another path inside, so its size and colour stay x's
      const svg = entry.querySelector('svg');
      if (svg) (svg.removeAttribute('data-icon'), draw(svg, CODE));
      // the label: the last element with text and no children ("Settings and privacy", in any language)
      const label = [...entry.querySelectorAll('*')].filter((el) => !el.children.length && el.textContent.trim()).pop();
      if (label) label.textContent = 'Scripts';

      const go = (e) => {
        stop(e);
        const box = menu.getBoundingClientRect();
        menu.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true, cancelable: true }));
        openList(box);
        keepFocus(menu);
      };
      entry.addEventListener('click', go);
      // x's arrow keys only know x's rows: step onto and off ours here, leave the rest to x
      menu.addEventListener('keydown', (e) => {
        if (!entry.isConnected) return;
        const at = document.activeElement;
        if (at === entry && (e.key === 'Enter' || e.key === ' ')) return go(e);
        const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
        const rows = [...menu.querySelectorAll('[role="menuitem"]')].filter((el) => el.offsetHeight);
        const next = step && rows.includes(at) && rows[rows.indexOf(at) + step];
        if (next && (at === entry || next === entry)) (stop(e), next.focus());
      }, true);
      row.before(copy);
    };

    // this script's row in the list
    document.addEventListener(EVENT, () => {
      const list = document.querySelector(`[${MENU}]`);
      if (!list) return;
      const row = document.createElement('button');
      row.type = 'button';
      row.setAttribute('role', 'menuitem');
      row.append(draw(document.createElementNS('http://www.w3.org/2000/svg', 'svg'), icon), name);
      row.onclick = () => (list.remove(), open());
      list.append(row);
    });
    // x builds its menu on every open: add the entry whenever it's missing
    let queued = false;
    const check = () => {
      queued = false;
      addEntry();
    };
    // the script starts before the page has a body
    const watch = () => {
      if (!document.querySelector('style[data-x13-list]')) {
        const style = document.createElement('style');
        style.setAttribute('data-x13-list', '');
        style.textContent = CSS;
        document.head.append(style);
      }
      new MutationObserver(() => queued || ((queued = true), requestAnimationFrame(check))).observe(document.body, { childList: true, subtree: true });
      check();
    };
    if (document.body) watch();
    else document.addEventListener('DOMContentLoaded', watch, { once: true });
  }

  GM_registerMenuCommand('settings', openSettings);
  navSettings('xshadow', 'M20.4 16.63c1.14-1.4 2-2.96 2.67-4.63l-.02-.06q-.91-2.34-2.44-4.3l-1.43 1.42A16 16 0 0 1 20.91 12q-.12.3-.37.79c-.37.7-.93 1.64-1.7 2.58C17.33 17.25 15.09 19 12 19q-1.29-.01-2.38-.37l-1.55 1.54A10 10 0 0 0 12 21c3.92 0 6.68-2.25 8.4-4.37M2.7 22.7l20-20-1.4-1.4-3.57 3.55A10 10 0 0 0 12 3C8.08 3 5.32 5.25 3.6 7.37A17 17 0 0 0 .93 12a17 17 0 0 0 3.8 5.86L1.28 21.3zM12 5C8.92 5 6.68 6.75 5.15 8.63A16 16 0 0 0 3.08 12l.38.79a16 16 0 0 0 2.68 3.66l2.41-2.42a4 4 0 0 1 5.48-5.48L16.3 6.3A8 8 0 0 0 12 5m0 5a2 2 0 0 0-1.93 2.52l2.45-2.45A2 2 0 0 0 12 10', openSettings);

  GM_addStyle(`
    .xshadow-note { box-sizing: border-box; display: flex; align-items: flex-start; gap: 6px; margin: 4px 0; color: rgb(113, 118, 123); --xshadow-state: rgb(0, 186, 124);
      font: 13px/16px var(--x-font-sans, TwitterChirp, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif); }
    .xshadow-note[data-state="bad"] { --xshadow-state: rgb(244, 33, 46); }
    .xshadow-dot { flex: none; width: 8px; height: 8px; margin-top: 4px; border-radius: 50%; background: var(--xshadow-state); opacity: .7; }
    .xshadow-note a { color: inherit; text-decoration: underline; }
    .xshadow-overlay { position: fixed; inset: 0; z-index: 2147483647; display: grid; place-items: center; background: rgba(91, 112, 131, .4);
      font: 15px/1.35 var(--x-font-sans, TwitterChirp, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif); }
    .xshadow-panel { color-scheme: light; --bg: #fff; --fg: #0f1419; --muted: #536471; --line: #cfd9de; --accent: var(--x-fg-brand, #1d9bf0);
      position: relative; inset: auto; display: block; margin: 0; padding: 0; border: 0;
      box-sizing: border-box; width: min(600px, calc(100vw - 32px)); max-height: calc(100vh - 32px); max-height: calc(100dvh - 32px);
      overflow: auto; overscroll-behavior: contain; outline: none;
      background: var(--bg); color: var(--fg); border-radius: 16px; box-shadow: 0 8px 28px rgba(0, 0, 0, .25); }
    .xshadow-panel.xshadow-dark { color-scheme: dark; --bg: #000; --fg: #e7e9ea; --muted: #71767b; --line: #333639; box-shadow: 0 0 0 1px #333639, 0 8px 28px rgba(0, 0, 0, .5); }
    .xshadow-panel * { box-sizing: border-box; font: inherit; color: inherit; }
    /* solid bars: nothing see-through (13c37/xtweaks docs/settings-panel.md) */
    .xshadow-panel header, .xshadow-panel footer { position: sticky; z-index: 1; display: flex; align-items: center; gap: 12px; background: var(--bg); }
    .xshadow-panel header { top: 0; height: 53px; padding: 0 12px 0 20px; border-bottom: 1px solid var(--line); }
    .xshadow-panel footer { bottom: 0; flex-wrap: wrap; justify-content: space-between; gap: 4px 16px; padding: 12px 20px;
      border-top: 1px solid var(--line); color: var(--muted); font-size: 13px; }
    .xshadow-panel .xshadow-credits { flex: 1 0 100%; }
    .xshadow-panel h2 { display: flex; align-items: baseline; gap: 8px; min-width: 0; margin: 0 auto 0 0; }
    .xshadow-panel h2 a { font-size: 17px; font-weight: 700; text-decoration: none; white-space: nowrap; }
    .xshadow-panel h2 a:hover, .xshadow-by a:hover, .xshadow-credits a:hover { text-decoration: underline; }
    .xshadow-version { color: var(--muted); font-size: 13px; }
    .xshadow-panel .xshadow-by a, .xshadow-panel .xshadow-credits a { color: inherit; text-decoration: none; }
    .xshadow-panel main { padding: 4px 20px 12px; }
    .xshadow-panel h3 { margin: 14px 0 4px; font-size: 17px; font-weight: 800; }
    .xshadow-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; min-height: 44px; padding: 8px 0; cursor: pointer; }
    .xshadow-row small { display: block; color: var(--muted); font-size: 13px; }
    .xshadow-panel a.xshadow-row { text-decoration: none; }
    .xshadow-panel .xshadow-open { flex: none; color: var(--accent); }
    .xshadow-row:hover .xshadow-open { text-decoration: underline; }
    .xshadow-switch { appearance: none; flex: none; position: relative; width: 44px; height: 24px; margin: 0; border-radius: 12px;
      background: var(--line); cursor: pointer; transition: background-color .2s; }
    .xshadow-switch::before { content: ""; position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%;
      background: #fff; transition: transform .2s; }
    .xshadow-switch:checked { background: var(--accent); }
    .xshadow-switch:checked::before { transform: translateX(20px); }
    .xshadow-panel button, .xshadow-link { border: 0; background: none; cursor: pointer; text-decoration: none; }
    .xshadow-link { color: var(--muted) !important; font-size: 14px; }
    .xshadow-link:hover { text-decoration: underline; }
    .xshadow-panel footer .xshadow-reset { padding: 0; color: #f4212e !important; font-size: 13px; }
    .xshadow-panel :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    /* round icon button, the cross drawn in css: no svg markup for x's trusted types */
    .xshadow-panel .xshadow-x { position: relative; flex: none; width: 36px; height: 36px; border-radius: 50%; transition: background-color .2s; }
    .xshadow-panel .xshadow-x:hover { background: color-mix(in srgb, var(--fg) 10%, transparent); }
    .xshadow-x::before, .xshadow-x::after { content: ""; position: absolute; top: 17px; left: 9px; width: 18px; height: 2px; border-radius: 1px;
      background: var(--fg); transform: rotate(45deg); }
    .xshadow-x::after { transform: rotate(-45deg); }
    /* small screens: fill the screen */
    @media (max-width: 600px) {
      .xshadow-overlay { place-items: stretch; }
      .xshadow-panel { width: 100vw; max-height: none; height: 100vh; height: 100dvh; border-radius: 0; }
    }
    @media (prefers-reduced-motion: reduce) { .xshadow-panel *, .xshadow-panel *::before { transition: none !important; } }
  `);
})();

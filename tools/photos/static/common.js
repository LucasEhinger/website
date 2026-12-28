// What every screen of the photo labeling tool shares: talking to the local
// server (labeler.py), small helpers for showing values, the header (tabs and
// the status menu), and the address.
//
// Each screen is its own file (label.js; review.js and tags.js to come) and
// registers itself with Labeler.view(). The address says which screen is open:
// #/label?album=…&photo=…, #/review, #/tags, #/apply. An older address with
// no screen (#album=…&photo=…) opens Label.
'use strict';
window.Labeler = (function () {
  const L = {};
  const $ = L.$ = (id) => document.getElementById(id);

  // config and session come from the server once, at the start.
  const app = L.app = { config: null, session: null, tab: null };

  // ------------------------------------------------------------- the server

  L.api = function (path, opts) {
    opts = opts || {};
    const init = { method: opts.method || 'GET' };
    if (opts.body !== undefined) {
      init.headers = { 'Content-Type': 'application/json' };
      init.body = JSON.stringify(opts.body);
    }
    return fetch(path, init).then((r) => r.json().then((body) => {
      if (!r.ok) throw new Error(body.error || r.statusText);
      return body;
    }));
  };
  L.post = (path, body) => L.api(path, { method: 'POST', body: body || {} });

  L.showProblem = function (err) {
    const p = $('problem');
    if (!err) { p.hidden = true; return; }
    p.textContent = err.message || String(err);
    p.hidden = false;
  };

  // ---------------------------------------------------------------- helpers

  L.esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, (c) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  };

  L.plural = function (n, one, many) { return n + ' ' + (n === 1 ? one : many || one + 's'); };

  L.ago = function (seconds) {
    if (!seconds) return '';
    const mins = Math.round((Date.now() / 1000 - seconds) / 60);
    if (mins < 1) return 'just now';
    if (mins < 60) return L.plural(mins, 'minute') + ' ago';
    return L.plural(Math.round(mins / 60), 'hour') + ' ago';
  };

  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
                  'August', 'September', 'October', 'November', 'December'];

  L.dateText = function (d) {
    if (!d) return '';
    const [y, m, day] = d.date.split('-');
    if (d.granularity === 8) return 'circa ' + y;
    if (d.granularity === 6) return y;
    if (d.granularity === 4) return MONTHS[+m - 1] + ' ' + y;
    return +day + ' ' + MONTHS[+m - 1] + ' ' + y;
  };

  L.creditText = function (c) {
    return c ? app.config.credit_types[c.type] + ' ' + c.name : '';
  };

  L.tagLabel = function (t) { return app.config.tag_labels[t] || t; };
  L.normTag = (t) => String(t).toLowerCase().replace(/[^a-z0-9]/g, '');

  L.FIELD_NAMES = { title: 'title', description: 'description', date_taken: 'date', credit: 'credit',
    acquired: 'how we got it', original: 'original', digitized: 'how it was digitized',
    item: 'physical item', tags_add: 'add tag', tags_remove: 'remove tag' };
  L.STATUS = { draft: 'Draft', submitted: 'Submitted', in_review: 'In review',
    changes_requested: 'Changes requested', approved: 'Approved', applied: 'Applied',
    rejected: 'Rejected', withdrawn: 'Withdrawn' };
  L.STATE_WORDS = { pending: 'waiting', approved: 'approved', rejected: 'rejected',
    sent_back: 'sent back', conflict: 'conflict', applied: 'applied' };

  // A value as words, for "Flickr has: …" and tooltips.
  L.shown = function (field, v) {
    if (v == null || v === '') return field === 'date_taken' ? 'unknown' : field === 'credit' ? 'none' : 'nothing';
    if (field === 'date_taken') return L.dateText(v);
    if (field === 'credit') return L.creditText(v);
    const h = app.config.history[field];
    if (h) return v.choice === 'other' ? 'Other: ' + v.note : (h.choices[v.choice] || v.choice);
    return String(v);
  };

  // A text box that starts small and grows with what's in it, up to a limit.
  L.grow = function (t) {
    t.style.height = 'auto';
    t.style.height = Math.min(t.scrollHeight + 2, 200) + 'px';   // + its borders
  };

  L.can = (role) => !!app.session && app.session.roles.includes(role);

  // ------------------------------------------------------- screens (tabs)

  const TABS = [
    { id: 'label', name: 'Label', title: 'Suggest titles, dates, credits and more' },
    { id: 'review', name: 'Review', title: 'Approve, edit or reject suggestions', role: ['review', 'apply'] },
    { id: 'tags', name: 'Tags', title: 'Tags and notes that need a hand edit to _data/photos.yml' },
    { id: 'apply', name: 'Apply', title: 'Write approved changes to Flickr', role: ['apply'] },
  ];
  const views = {};
  const allowed = (id) => {
    const t = TABS.find((x) => x.id === id);
    return !!t && (!t.role || t.role.some(L.can));
  };

  // A screen registers what to do when it's shown (with the address's
  // parameters) and when Reload from Flickr is pressed.
  L.view = function (id, handlers) { views[id] = handlers; };

  L.route = function () {
    const h = location.hash.slice(1);
    if (!h.startsWith('/')) return { tab: 'label', params: new URLSearchParams(h) };
    const [path, query] = h.slice(1).split('?');
    return { tab: path || 'label', params: new URLSearchParams(query || '') };
  };

  // Rewrite the open screen's parameters without adding to the history.
  L.setParams = function (params) {
    const q = new URLSearchParams(params).toString();
    history.replaceState(null, '', '#/' + app.tab + (q ? '?' + q : ''));
  };

  L.isTab = (id) => app.tab === id;

  function drawTabs() {
    $('tabs').innerHTML = TABS.filter((t) => allowed(t.id)).map((t) =>
      '<a href="#/' + t.id + '" data-tab="' + t.id + '" title="' + L.esc(t.title) + '"' +
      (t.id === app.tab ? ' aria-current="page"' : '') + '>' + t.name + '</a>').join('');
  }

  function showTab() {
    const r = L.route();
    const tab = allowed(r.tab) ? r.tab : 'label';
    const changed = tab !== app.tab;
    app.tab = tab;
    document.body.dataset.tab = tab;
    document.querySelectorAll('[data-view]').forEach((v) => { v.hidden = v.dataset.view !== tab; });
    drawTabs();
    document.title = TABS.find((t) => t.id === tab).name + ' · MITOC photo labeling';
    if (changed) L.showProblem(null);
    if (views[tab] && views[tab].show) views[tab].show(r.params);
    else L.setParams(r.params);
  }

  // ------------------------------------------------------ the status menu

  // Who you are, when Flickr was last read (with Reload), and label files not
  // yet committed or pushed. The button's dot shows unshared work without
  // opening the menu.
  let status = null;
  let menuOpen = false;
  let reloading = false;

  function gitLines(g) {
    if (!g || !g.available) return ['Not in a git repository.'];
    const out = [];
    if (g.changed) out.push(L.plural(g.changed, 'batch', 'batches') + ' changed since your last commit.');
    if (g.ahead) out.push(g.branch + ' is ' + L.plural(g.ahead, 'commit') + ' ahead of ' + g.upstream + ': not pushed.');
    if (g.behind) out.push(g.upstream + ' has ' + L.plural(g.behind, 'commit') + ' you haven’t pulled.');
    return out.length ? out : ['Everything is committed and pushed.'];
  }
  const unshared = (g) => !!g && g.available && (g.changed > 0 || g.ahead > 0);

  function drawStatus() {
    const s = app.session;
    if (!s) return;
    const g = status && status.git;
    const flag = unshared(g);
    const fetched = status && status.flickr_fetched_at;
    $('status-button').innerHTML = '<span class="who">' + L.esc(s.name) + '</span>' +
      (flag ? '<span class="dot" aria-hidden="true"></span><span class="visually-hidden">, label files not shared yet</span>' : '') +
      '<span aria-hidden="true">▾</span>';
    $('status-button').setAttribute('aria-expanded', String(menuOpen));
    $('status-button').title = flag ? 'Label files not committed or pushed' : 'Who you are, Flickr and git';
    const roles = { label: 'label', review: 'review', apply: 'apply to Flickr' };
    const can = s.roles.length ? 'Can ' + s.roles.map((r) => roles[r] || r).join(', ').replace(/, ([^,]*)$/, ' and $1') + '.' : 'Can browse.';
    $('status-menu').hidden = !menuOpen;
    $('status-menu').innerHTML =
      '<section><h2>' + L.esc(s.name) + '</h2><p class="quiet">' + L.esc(can) + '</p></section>' +
      '<section><h2>Flickr</h2><p class="quiet">' + (fetched ? 'Read ' + L.esc(L.ago(fetched)) + '.' : 'Not read yet.') + '</p>' +
        '<button type="button" class="button" id="reload"' + (reloading ? ' disabled>Reloading…' : '>Reload from Flickr') +
        '</button></section>' +
      '<section><h2>Label files</h2>' + gitLines(g).map((l) =>
        '<p class="' + (flag ? 'unshared' : 'quiet') + '">' + L.esc(l) + '</p>').join('') +
        '<p class="quiet small">The tool never commits or pushes; do that yourself.</p></section>';
  }

  let statusTimer = null;
  // Ask the server again, shortly (several saves in a row make one request).
  L.refreshStatus = function (now) {
    clearTimeout(statusTimer);
    statusTimer = setTimeout(() => {
      L.api('/api/status').then((s) => { status = s; drawStatus(); }).catch(() => {});
    }, now ? 0 : 700);
  };

  function setMenu(open, focusButton) {
    menuOpen = open;
    if (open) L.refreshStatus(true);
    drawStatus();
    if (!open && focusButton) $('status-button').focus();
  }

  function reload() {
    if (reloading) return;
    reloading = true;
    drawStatus();
    const v = views[app.tab];
    const done = v && v.reload ? v.reload() : L.api('/api/albums?refresh=1');
    Promise.resolve(done).catch(L.showProblem).finally(() => {
      reloading = false;
      drawStatus();
      L.refreshStatus(true);
    });
  }

  // ------------------------------------------------------------------ start

  // Resolves once config and session have loaded and the header is drawn.
  L.ready = Promise.all([L.api('/api/config'), L.api('/api/session')]).then(([config, session]) => {
    app.config = config;
    app.session = session;
    drawStatus();
    L.refreshStatus(true);
    window.addEventListener('hashchange', showTab);
    // Screens register as their scripts load, before this runs.
    showTab();
  });
  L.ready.catch(L.showProblem);

  $('status-button').addEventListener('click', () => setMenu(!menuOpen));
  $('status-menu').addEventListener('click', (e) => { if (e.target.closest('#reload')) reload(); });
  document.addEventListener('click', (e) => {
    if (menuOpen && !e.target.closest('#status')) setMenu(false);
  });
  document.addEventListener('keydown', (e) => {
    if (menuOpen && e.key === 'Escape') { setMenu(false, true); e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);

  // Keep "Read … ago" current while the menu is open.
  setInterval(() => { if (menuOpen) drawStatus(); }, 60e3);

  return L;
})();

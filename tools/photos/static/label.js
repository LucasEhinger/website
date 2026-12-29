// The Label screen: browse albums and photos, see what each is missing, and
// suggest changes to one photo or several at a time. Edits are saved as you
// leave each field, into your current draft batch. Everything comes from the
// local server (labeler.py), which reads Flickr and keeps the batches; the
// page never decides a suggestion's starting value. Shared helpers and the
// header are in common.js.
'use strict';
(function (L) {
  const { $, api, post, esc, showProblem, plural, dateText, creditText, tagLabel, normTag, shown, grow,
    FIELD_NAMES, STATUS, STATE_WORDS } = L;

  const state = {
    config: null,
    albums: [],
    album: null,      // the open album
    photos: [],       // its photos
    filter: 'all',    // 'all', 'any' (needs info), or a kind of missing info
    selected: null,   // the photo last clicked (the one the viewer opens)
    selection: new Set(),   // every selected photo, always including `selected`
    anchor: null,     // where a shift-click range starts
    albumEditing: false,   // the album's edit panel is open
    albumQuery: '',   // what's typed in the album search
    batchListOpen: false,   // "My batches" is open
    session: null,    // who is using the tool and what they can do
    label: { current: null, batches: [], changes: [], notes: {}, others: {} },
    byKey: {},        // my changes, by change key
    draftPhotos: new Set(),   // photos with a change in one of my drafts
    othersByPhoto: {},        // photo id -> lines about other people's open changes
    suggest: { tags: [], credits: [] },
    errors: {},       // change key -> what went wrong saving it
    saved: {},        // change key -> when it was last saved
  };

  // ------------------------------------------------------------- helpers

  const counted = (p) => p.missing.filter((m) => state.config.counted.includes(m));
  const isUntitledAlbum = (a) => a.missing.includes('title');

  // --------------------------------------------------------- the address

  // #/label?album=<id>&photo=<id>, so a reload comes back to the same place.
  function writeHash() {
    if (!L.isTab('label')) return;
    const h = new URLSearchParams();
    if (state.album) h.set('album', state.album.id);
    if (state.selected) h.set('photo', state.selected);
    L.setParams(h);
  }

  // -------------------------------------------------------------- albums

  function albumYears(a) {
    if (!a.first_year) return 'undated';
    return a.first_year === a.last_year ? String(a.first_year) : a.first_year + '–' + a.last_year;
  }

  // Every word typed must match the album's title, description, credit or
  // years. A year matches any album whose photos span it ("1994" finds
  // 1992–1995).
  function albumMatches(a, query) {
    const text = [a.title, a.description, a.credit && a.credit.name, albumYears(a)].join(' ').toLowerCase();
    return query.toLowerCase().split(/\s+/).filter(Boolean).every((w) =>
      text.includes(w) || (/^\d{4}$/.test(w) && a.first_year && +w >= a.first_year && +w <= a.last_year));
  }

  function shownAlbums() { return state.albums.filter((a) => albumMatches(a, state.albumQuery)); }

  function drawAlbums() {
    const albums = shownAlbums();
    $('album-count').textContent = state.albumQuery
      ? albums.length + ' of ' + plural(state.albums.length, 'album')
      : plural(state.albums.length, 'album');
    $('album-list').innerHTML = albums.length ? albums.map((a) => {
      const current = state.album && state.album.id === a.id;
      return '<li><button type="button" class="album" data-album="' + esc(a.id) + '" aria-current="' + current + '">' +
        '<img src="' + esc(a.cover || '') + '" alt="">' +
        '<span class="name' + (isUntitledAlbum(a) ? ' untitled' : '') + '">' + esc(a.title || 'No title') + '</span>' +
        '<span class="counts">' + esc(albumYears(a)) + ', ' + plural(a.count, 'photo') +
          (a.need_info ? ', <span class="need">' + a.need_info + ' need info</span>' : '') + '</span>' +
        '</button></li>';
    }).join('') : '<li class="hint">No albums match "' + esc(state.albumQuery) + '".</li>';
  }

  function openAlbum(id, opts) {
    opts = opts || {};
    const a = state.albums.find((x) => x.id === id);
    if (!a) return Promise.resolve();
    state.album = a;
    state.albumEditing = false;
    state.selected = opts.photo || null;
    state.anchor = state.selected;
    if (!opts.keepFilter) state.filter = 'all';
    drawAlbums();
    $('album-title').textContent = 'Loading…';
    $('grid').innerHTML = '';
    return api('/api/albums/' + encodeURIComponent(id) + (opts.refresh ? '?refresh=1' : '')).then((data) => {
      if (state.album.id !== id) return;   // another album was picked meanwhile
      state.album = Object.assign({}, a, data.album);
      state.photos = data.photos;
      if (state.selected && !state.photos.some((p) => p.id === state.selected)) state.selected = null;
      state.selection = new Set(state.selected ? [state.selected] : []);
      drawAlbumHead();
      drawAlbumEdit();
      drawGrid();
      drawSelbar();
      drawDetails();
      writeHash();
      showProblem(null);
    }).catch(showProblem);
  }

  // The album's value for a field: this draft's change, else Flickr's.
  function albumValue(f) {
    const c = draftChange('album/' + state.album.id + '/' + f);
    return c ? c.to : state.album[f];
  }

  function drawAlbumHead() {
    const a = state.album;
    const title = $('album-title');
    const t = albumValue('title'), drafted = state.label.changes.some((c) =>
      c.target === 'album' && c.id === a.id && c.batch === state.label.current);
    title.textContent = t || 'No title';
    title.className = isUntitledAlbum(a) && t === a.title ? 'untitled' : '';
    const panelName = document.querySelector('#album-edit .panel-head .name');
    if (panelName) panelName.textContent = t || 'No title';
    const facts = [];
    if (albumValue('description')) facts.push(esc(albumValue('description')));
    if (albumValue('credit')) facts.push(esc(creditText(albumValue('credit'))) + '.');
    if (drafted) facts.push('<span class="drafted">Edited in your draft.</span>');
    facts.push('<a href="' + esc(a.flickr_url) + '" target="_blank" rel="noopener">Album on Flickr</a>');
    $('album-facts').innerHTML = facts.join(' ');
    $('album-tools').hidden = !canLabel();
    drawFilters();
  }

  // ------------------------------------------------------------- filters

  function matches(p, filter) {
    if (filter === 'all') return true;
    if (filter === 'any') return counted(p).length > 0;
    return p.missing.includes(filter);
  }

  function drawFilters() {
    const choices = [['all', 'All'], ['any', 'Needs info']].concat(
      Object.entries(state.config.missing).map(([k, label]) => [k, 'No ' + label.toLowerCase()]));
    $('filters').innerHTML = choices.map(([k, label]) => {
      const n = state.photos.filter((p) => matches(p, k)).length;
      return '<button type="button" data-filter="' + k + '" aria-pressed="' + (state.filter === k) + '"' +
        (n || k === 'all' ? '' : ' disabled') + '>' + esc(label) + '<span class="n">' + n + '</span></button>';
    }).join('');
  }

  function visiblePhotos() { return state.photos.filter((p) => matches(p, state.filter)); }

  // ---------------------------------------------------------------- grid

  // A title most of the album shares (often the album's own) tells its photos
  // apart no better than none, so those captions, and untitled ones, give the
  // photo's number and date instead: "Photo 12, circa 1993".
  function captionFor(p, i) {
    const same = state.photos.filter((x) => x.title && x.title === p.title).length;
    const shared = state.photos.length >= 3 && same > state.photos.length / 2;
    if (p.title && !shared) return p.title;
    const date = dateText(p.date_taken);
    return 'Photo ' + (i + 1) + (date ? ', ' + date : '');
  }

  function drawGrid() {
    const photos = visiblePhotos();
    $('grid').innerHTML = photos.map((p, i) => {
      const miss = counted(p);
      const all = p.missing.map((m) => state.config.missing[m].toLowerCase());
      return '<div class="photo' + (p.id === state.selected ? ' active' : '') + '" role="option" id="photo-' + esc(p.id) + '" data-photo="' + esc(p.id) + '"' +
        ' aria-selected="' + state.selection.has(p.id) + '"' +
        (all.length ? ' title="Missing: ' + esc(all.join(', ')) + '"' : '') + '>' +
        '<span class="thumb"><img src="' + esc(p.thumb) + '" alt="" loading="lazy">' +
        '<span class="pick" data-pick="' + esc(p.id) + '" title="Select (add to the selection)"></span></span>' +
        '<span class="marks" data-marks="' + esc(p.id) + '">' + marksHtml(p.id) + '</span>' +
        '<span class="caption">' + esc(captionFor(p, i)) + '</span>' +
        (miss.length ? '<span class="badge" aria-label="' + plural(miss.length, 'thing') + ' missing">' + miss.length + '</span>' : '') +
        '</div>';
    }).join('');
    const empty = $('grid-empty');
    empty.hidden = photos.length > 0;
    empty.textContent = state.photos.length ? 'No photos in this album match. Choose "All" to see them all.' : 'This album has no photos.';
    const grid = $('grid');
    if (state.selected) grid.setAttribute('aria-activedescendant', 'photo-' + state.selected);
    else grid.removeAttribute('aria-activedescendant');
  }

  // Selecting: a click picks one photo; shift-click picks a range from the
  // last one clicked; ⌘/Ctrl-click or the tick box adds or removes one.
  function showSelection(scroll) {
    setAlbumEditing(false);   // picking a photo brings its details back
    document.querySelectorAll('.photo').forEach((m) => {
      m.setAttribute('aria-selected', String(state.selection.has(m.dataset.photo)));
      m.classList.toggle('active', m.dataset.photo === state.selected);   // where the arrow keys move from
    });
    $('grid').classList.toggle('multi', state.selection.size > 1);
    const el = state.selected && $('photo-' + state.selected);
    if (el) {
      $('grid').setAttribute('aria-activedescendant', el.id);
      if (scroll) el.scrollIntoView({ block: 'nearest' });
    }
    drawSelbar();
    drawDetails();
    writeHash();
  }

  function select(id, scroll) {
    state.selected = state.anchor = id;
    state.selection = new Set(id ? [id] : []);
    showSelection(scroll);
  }

  function toggle(id) {
    if (state.selection.has(id) && state.selection.size > 1) {
      state.selection.delete(id);
      if (state.selected === id) state.selected = Array.from(state.selection).pop();
    } else if (!state.selection.has(id)) {
      state.selection.add(id);
      state.selected = id;
    }
    state.anchor = state.selected;
    showSelection();
  }

  function selectRange(id, scroll) {
    const photos = visiblePhotos();
    const from = photos.findIndex((p) => p.id === (state.anchor || state.selected));
    const to = photos.findIndex((p) => p.id === id);
    if (to < 0) return;
    const lo = Math.min(from < 0 ? to : from, to), hi = Math.max(from < 0 ? to : from, to);
    state.selection = new Set(photos.slice(lo, hi + 1).map((p) => p.id));
    state.selected = id;
    showSelection(scroll);
  }

  function selectAll() {
    const photos = visiblePhotos();
    if (!photos.length) return;
    state.selection = new Set(photos.map((p) => p.id));
    if (!state.selection.has(state.selected)) state.selected = state.anchor = photos[0].id;
    showSelection();
  }

  function selectedPhotos() { return state.photos.filter((p) => state.selection.has(p.id)); }

  function drawSelbar() {
    const bar = $('selbar');
    if (!canLabel()) { bar.hidden = true; return; }
    bar.hidden = false;
    const n = state.selection.size, shown = visiblePhotos().length;
    // How to select several is in the shortcuts under the details panel.
    bar.innerHTML = '<button type="button" class="button" data-sel="all" title="Shift-click a photo for a range; ⌘/Ctrl-click or tick its box to add or remove one">Select all ' + shown + ' shown</button>' +
      (n ? '<button type="button" class="button" data-sel="clear">Clear (' + n + ' selected)</button>' : '');
  }

  // ------------------------------------------------------------- details

  function drawDetails() {
    const ps = selectedPhotos(), p = ps[0];
    const box = $('details');
    if (!p) {
      box.innerHTML = '<p class="hint">Select a photo to see what\'s known about it.</p>' + keysHelp();
      return;
    }
    if (canLabel()) { box.innerHTML = editHtml(ps); box.querySelectorAll('[data-grow]').forEach(grow); updateStatuses(); drawChips(); return; }
    const none = '<span class="none">Missing</span>';
    const rows = [];
    rows.push(['Date', p.date_taken ? esc(dateText(p.date_taken)) : none]);
    rows.push(['Description', p.description ? esc(p.description) : none]);
    rows.push(['Credit', p.credit ? esc(creditText(p.credit))
      : p.credit_from_album ? esc(creditText(p.credit_from_album)) + ' <span class="quiet">(from the album)</span>'
      : none]);
    rows.push(['Tags', tagsHtml(p)]);

    const hist = Object.entries(state.config.history).map(([field, h]) => {
      const v = p.history[field];
      if (!v) return [h.label, '<span class="quiet">Not recorded</span>'];
      const label = h.choices[v.choice] || v.choice;
      return [h.label, esc(v.choice === 'other' ? 'Other: ' + v.note : label)];
    });
    hist.push(['Physical item', p.history.item ? esc(p.history.item) : '<span class="quiet">Not recorded</span>']);

    box.innerHTML = photoHead(p) +
      '<h2' + (p.title ? '' : ' class="untitled"') + '>' + esc(p.title || 'No title') + '</h2>' +
      '<dl class="facts">' + rows.map(([k, v]) => '<dt>' + k + '</dt><dd>' + v + '</dd>').join('') + '</dl>' +
      '<h3 class="section-head">Where it came from</h3>' +
      '<dl class="facts">' + hist.map(([k, v]) => '<dt>' + esc(k) + '</dt><dd>' + v + '</dd>').join('') + '</dl>' +
      '<p class="actions"><a class="button" href="' + esc(p.flickr_url) + '" target="_blank" rel="noopener">Open on Flickr</a></p>' +
      keysHelp();
  }

  // The top of the details panel: the photo, where it is among those shown and
  // what it's missing. It stays in view while the fields below scroll.
  function photoHead(p) {
    const photos = visiblePhotos(), i = photos.findIndex((x) => x.id === p.id);
    const miss = p.missing.map((m) => state.config.missing[m].toLowerCase());
    return '<div class="photo-head">' +
      '<button type="button" class="preview" id="preview" aria-label="Show larger" title="Show larger (Enter)"><img src="' + esc(p.medium) + '" alt=""></button>' +
      '<p class="head-line">' + (i >= 0 ? '<span>Photo ' + (i + 1) + ' of ' + photos.length + '</span>' : '') +
        (miss.length ? '<span class="needs">Missing: ' + esc(miss.join(', ')) + '</span>' : '') + '</p></div>';
  }

  function tagsHtml(p) {
    const hidden = state.config.hidden_tags;
    const tags = p.tags.filter((t) => !hidden.includes(t) && !/^\d{4}$/.test(t));
    if (!tags.length) return '<span class="none">None</span>';
    const rows = state.config.tag_groups.map((g) => [g.name, tags.filter((t) => g.tags.includes(t))]);
    const grouped = new Set(state.config.tag_groups.flatMap((g) => g.tags));
    rows.push(['More', tags.filter((t) => !grouped.has(t))]);
    const html = rows.filter(([, ts]) => ts.length).map(([name, ts]) =>
      '<div class="tag-row"><span class="group">' + esc(name) + '</span>' +
      ts.map((t) => '<span class="tag">' + esc(tagLabel(t)) + '</span>').join('') + '</div>').join('');
    const placeless = p.missing.includes('place') ? '<div class="tag-row"><span class="none">No place tag</span></div>' : '';
    return html + placeless;
  }

  function keysHelp() {
    return '<p class="keys">' + (canLabel() ? 'To select several, shift-click a photo for a range, or ⌘/Ctrl-click (or tick the box on a photo) to add or remove one. ' : '') +
      '<kbd>←</kbd> <kbd>→</kbd> <kbd>↑</kbd> <kbd>↓</kbd> move between photos (hold <kbd>Shift</kbd> to select a range), ' +
      '<kbd>⌘/Ctrl</kbd>+<kbd>A</kbd> selects all shown, <kbd>Esc</kbd> clears the selection, ' +
      '<kbd>Enter</kbd> shows one larger, <kbd>N</kbd> jumps to the next photo that needs info, ' +
      '<kbd>/</kbd> searches albums, <kbd>[</kbd> hides or shows the albums.' +
      (canLabel() ? ' In a field, <kbd>Esc</kbd> saves it and goes back to the photos.' : '') + '</p>';
  }

  // ------------------------------------------------- my suggestions (state)

  const canLabel = () => L.can('label');

  function applyLabel(label) {
    state.label = label;
    state.byKey = {};
    label.changes.forEach((c) => { (state.byKey[c.key] = state.byKey[c.key] || []).push(c); });
    state.draftPhotos = new Set(label.changes.filter((c) => c.target === 'photo' && c.batch_status === 'draft').map((c) => c.id));
    state.othersByPhoto = {};
    Object.entries(label.others).forEach(([key, list]) => {
      const [target, id, field] = key.split('/');
      if (target !== 'photo') return;
      list.forEach((e) => {
        const what = field.startsWith('tags_') ? FIELD_NAMES[field] + ' ' + (e.to || key.split('/')[3]) : FIELD_NAMES[field] + ' → ' + shown(field, e.to);
        (state.othersByPhoto[id] = state.othersByPhoto[id] || []).push(e.author + ' suggests: ' + what + ' (' + (STATUS[e.batch_status] || e.batch_status).toLowerCase() + ')');
      });
    });
  }

  const draftChange = (key) => (state.byKey[key] || []).find((c) => c.batch === state.label.current);
  const otherChange = (key) => (state.byKey[key] || []).find((c) => c.batch !== state.label.current);

  function marksHtml(pid) {
    return (state.draftPhotos.has(pid) ? '<span class="mark" title="Changed in one of your drafts">✎</span>' : '') +
      (state.othersByPhoto[pid] ? '<span class="mark theirs" title="' + esc(state.othersByPhoto[pid].join('\n')) + '">◆</span>' : '');
  }
  function updateMarks() {
    document.querySelectorAll('[data-marks]').forEach((m) => { m.innerHTML = marksHtml(m.dataset.marks); });
  }

  // What to say under a field: an error, the draft's change (with undo), or a
  // change already in another of my batches. With several photos selected the
  // key is "multi/<field>" and the answer counts across them.
  function statusFor(key) {
    if (state.errors[key]) return '<span class="err">' + esc(state.errors[key]) + '</span>';
    const out = [];
    if (key.startsWith('multi/')) {
      const keys = selectedPhotos().map((p) => 'photo/' + p.id + '/' + key.slice(6));
      const n = keys.filter(draftChange).length, others = keys.filter((k) => !draftChange(k) && otherChange(k)).length;
      if (n) out.push('Changed on ' + n + ' of ' + keys.length + ' photos. <button type="button" class="link" data-undo="' + esc(key) + '">Undo</button>');
      if (others) out.push(others + ' of them already ' + (others === 1 ? 'has' : 'have') + ' a suggestion from you in another batch.');
    } else {
      const mine = draftChange(key);
      const other = !mine && otherChange(key);
      if (mine) {
        out.push('Changed. Flickr has: ' + esc(shown(mine.field, mine.from)) + '. ' +
          '<button type="button" class="link" data-undo="' + esc(key) + '">Undo</button>');
      } else if (other) {
        out.push('You suggested “' + esc(shown(other.field, other.to)) + '” in “' + esc(batchName(other.batch)) +
          '” (' + esc((STATUS[other.batch_status] || other.batch_status).toLowerCase()) + ').');
      }
    }
    if (state.saved[key] && Date.now() - state.saved[key] < 2000) out.push('<span class="ok">Saved</span>');
    return out.join(' ');
  }
  function updateStatuses() {
    document.querySelectorAll('[data-status]').forEach((el) => { el.innerHTML = statusFor(el.dataset.status); });
  }
  function batchName(id) {
    const b = state.label.batches.find((x) => x.id === id);
    return b ? (b.label || b.id) : id;
  }

  // Saves go to the server one at a time, in order, so a slow reply can't
  // overwrite a newer one. `request` is built when the field is left, so it
  // keeps the photo and album it was typed into.
  let queue = Promise.resolve();
  function send(key, request, after) {
    // Clear the old error when this request starts, not when it is queued:
    // an earlier save that fails afterwards must not leave its error behind.
    const done = queue.then(() => { delete state.errors[key]; return request(); }).then((res) => {
      applyLabel(res.label);
      state.saved[key] = Date.now();
      afterChange();
      if (after) after();
      setTimeout(updateStatuses, 2200);
      return res;
    }).catch((err) => { state.errors[key] = err.message; updateStatuses(); });
    queue = done;
    return done;
  }
  function afterChange() {
    updateStatuses(); updateMarks(); drawBatchBar(); drawChips();
    if (state.album) drawAlbumHead();
    L.refreshStatus();
  }

  // -------------------------------------------------------- the edit panel

  const GRAN = [['', 'Unknown'], ['0', 'Exact day'], ['4', 'Month'], ['6', 'Year'], ['8', 'Circa year']];
  const SHAPE = { 0: 'YYYY-MM-DD', 4: 'YYYY-MM', 6: 'YYYY', 8: 'YYYY' };

  function flickrValue(p, f) {
    return state.config.history[f] || f === 'item' ? (p.history[f] || null) : p[f];
  }

  // With several photos a field is either the same on all of them or MIXED.
  const MIXED = { mixed: true };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const valueOf = (p, f) => { const c = draftChange('photo/' + p.id + '/' + f); return c ? c.to : flickrValue(p, f); };
  function sharedValue(ps, f) {
    const v = ps.map((p) => valueOf(p, f));
    return v.every((x) => same(x, v[0])) ? v[0] : MIXED;
  }
  // The key a field's status and errors are kept under.
  const skey = (ps, f) => ps.length === 1 ? 'photo/' + ps[0].id + '/' + f : 'multi/' + f;

  function editHtml(ps) {
    const multi = ps.length > 1, p = ps[0];
    const K = (f) => skey(ps, f);
    const val = (f) => sharedValue(ps, f);
    const mixed = (v) => v === MIXED;
    const field = (label, f, control) => '<div class="field" data-field="' + f + '"><span class="lbl">' + label + '</span>' +
      control + '<p class="status" data-status="' + K(f) + '" aria-live="polite"></p></div>';
    const opts = (pairs, cur) => pairs.map(([v, l]) => '<option value="' + esc(v) + '"' + (String(v) === String(cur) ? ' selected' : '') + '>' + esc(l) + '</option>').join('');
    const mixedOpt = '<option value="__mixed" selected disabled hidden>Mixed</option>';
    const textValue = (v) => (mixed(v) ? '' : esc(v || ''));
    const mixedHint = (v) => (mixed(v) ? ' placeholder="Mixed values"' : '');
    const cur = state.label.batches.find((b) => b.id === state.label.current);

    const d = val('date_taken');
    const c = val('credit');
    const history = Object.entries(state.config.history).map(([f, h]) => {
      const v = val(f);
      const choices = Object.entries(h.choices);
      if (v && !mixed(v) && !h.choices[v.choice]) choices.push([v.choice, v.choice]);
      return field(h.label, f,
        '<div class="row"><select data-edit="history" data-part="choice" aria-label="' + esc(h.label) + '">' + (mixed(v) ? mixedOpt : '') +
        '<option value="">Not recorded</option>' + opts(choices, !mixed(v) && v && v.choice) + '</select>' +
        '<input type="text" data-edit="history" data-part="note" placeholder="What is it?" aria-label="' + esc(h.label) + ' (other)" value="' +
        esc(!mixed(v) && v ? v.note : '') + '"' + (!mixed(v) && v && v.choice === 'other' ? '' : ' hidden') + '></div>');
    }).join('');

    // One row of thumbnails fits the panel; the rest are counted.
    const STRIP = 6;
    const head = multi
      ? '<div class="photo-head multihead"><p><strong>' + ps.length + ' photos selected.</strong> ' +
        '<button type="button" class="link" data-sel="clear">Clear selection</button></p>' +
        '<div class="strip">' + ps.slice(0, STRIP).map((x) => '<img src="' + esc(x.thumb) + '" alt="">').join('') +
        (ps.length > STRIP ? '<span class="quiet">+' + (ps.length - STRIP) + '</span>' : '') + '</div></div>' +
        '<p class="quiet multinote">What you change here changes all of them. “Mixed” means they differ; leave a field alone to keep each photo\'s own value.</p>'
      : photoHead(p);

    return head +
      '<p class="draftnote">' + (cur ? 'Edits go into <strong>' + esc(cur.label || cur.id) + '</strong>.'
        : 'Your first edit starts a new draft, named after the album.') + '</p>' +
      '<h3 class="group">What it shows</h3>' +
      field('Title', 'title', '<input type="text" data-edit="text" aria-label="Title" value="' + textValue(val('title')) + '"' + mixedHint(val('title')) + '>') +
      field('Description', 'description', '<textarea rows="2" data-edit="text" data-grow aria-label="Description"' + mixedHint(val('description')) + '>' + textValue(val('description')) + '</textarea>') +
      '<div class="field"><span class="lbl">Tags' + (multi ? ' (a count like 2/5 means only some have it)' : '') + '</span><div class="chips" id="chips"></div>' +
        '<div class="tag-add"><input type="text" id="tag-input" list="tag-suggest" placeholder="' + (multi ? 'Add a tag to all' : 'Add a tag') + '" aria-label="Add a tag" autocomplete="off">' +
        '<button type="button" class="button" id="tag-add">Add</button></div>' +
        '<p class="tag-note" id="tag-note"></p><p class="status" data-status="' + K('tags') + '" aria-live="polite"></p></div>' +
      '<h3 class="group">When</h3>' +
      field('Date taken', 'date_taken',
        '<div class="row"><select data-edit="date" data-part="gran" aria-label="Date precision">' + (mixed(d) ? mixedOpt : '') +
        opts(GRAN, !mixed(d) && d ? d.granularity : '') + '</select>' +
        '<input type="text" data-edit="date" data-part="text" aria-label="Date" placeholder="' + (mixed(d) ? 'Mixed' : d ? SHAPE[d.granularity] : '') +
        '" value="' + esc(!mixed(d) && d ? d.date : '') + '"' + (!mixed(d) && d ? '' : ' disabled') + '></div>') +
      '<h3 class="group">Where it came from</h3>' +
      field('Credit', 'credit',
        '<div class="row"><select data-edit="credit" data-part="type" aria-label="Credit type">' + (mixed(c) ? mixedOpt : '') + '<option value="">No credit</option>' +
        opts(Object.entries(state.config.credit_types), !mixed(c) && c && c.type) + '</select>' +
        '<input type="text" data-edit="credit" data-part="name" list="credit-names" aria-label="Credit name" placeholder="' + (mixed(c) ? 'Mixed' : 'Name') + '" value="' +
        esc(!mixed(c) && c ? c.name : '') + '"' + (!mixed(c) && c ? '' : ' disabled') + '></div>') +
      // Labels beside their controls: short choices, so one line each.
      '<div class="inline-fields">' + history +
      field('Physical item', 'item', '<input type="text" data-edit="text" aria-label="Physical item" placeholder="' + (mixed(val('item')) ? 'Mixed values' : 'Slide box 3, sleeve 14') + '" value="' +
        textValue(val('item')) + '">') + '</div>' +
      (multi ? '' :
        '<h3 class="group">For reviewers</h3>' +
        '<div class="field" data-field="note"><textarea rows="2" data-edit="note" aria-label="Note to reviewers" placeholder="e.g. Suggest grouping “construction” under Program?">' +
          esc(state.label.notes['photo/' + p.id] || '') + '</textarea>' +
          '<p class="status" data-status="' + K('note') + '" aria-live="polite"></p></div>' +
        '<p class="actions"><a class="button" href="' + esc(p.flickr_url) + '" target="_blank" rel="noopener">Open on Flickr</a></p>') +
      keysHelp();
  }

  // Tags across the selected photos: Flickr's, with this draft's removals and
  // additions applied. A tag on only some of them shows a count. Redrawn
  // alone so the box you're typing in keeps focus.
  function drawChips() {
    const el = $('chips'), ps = selectedPhotos();
    if (!el || !ps.length) return;
    const hidden = state.config.hidden_tags;
    const tags = new Map();   // normalized -> {raw, has, removed, added}
    const entry = (n, raw) => { if (!tags.has(n)) tags.set(n, { raw: raw, has: 0, removed: 0, added: 0 }); return tags.get(n); };
    const inDraft = (c) => c.batch === state.label.current;
    ps.forEach((p) => {
      const mine = state.label.changes.filter((c) => c.target === 'photo' && c.id === p.id && c.field.startsWith('tags_') && inDraft(c));
      const removed = new Set(mine.filter((c) => c.field === 'tags_remove').map((c) => c.tag));
      p.tags.filter((t) => !hidden.includes(t) && !/^\d{4}$/.test(t)).forEach((t) => {
        const e = entry(normTag(t), t);
        if (removed.has(normTag(t))) e.removed++; else e.has++;
      });
      mine.filter((c) => c.field === 'tags_add').forEach((c) => { const e = entry(c.tag, c.to); e.raw = c.to; e.added++; e.has++; });
    });
    const total = ps.length;
    el.innerHTML = Array.from(tags.values()).map((e) => {
      const name = esc(state.config.tag_labels[normTag(e.raw)] || e.raw);
      if (!e.has) {
        return '<span class="tag removed">' + name + ' <button type="button" class="link" data-tag-add="' + esc(e.raw) + '">undo</button></span>';
      }
      return '<span class="tag' + (e.added ? ' added' : '') + '">' + (e.added ? '+ ' : '') + name +
        (e.has < total ? ' <span class="count">' + e.has + '/' + total + '</span>' : '') +
        (e.has < total ? ' <button type="button" class="link" data-tag-add="' + esc(e.raw) + '" title="Add to all selected photos">+all</button>' : '') +
        ' <button type="button" data-tag-remove="' + esc(e.raw) + '" aria-label="Remove tag ' + esc(e.raw) + (total > 1 ? ' from all' : '') + '">×</button></span>';
    }).join('') || '<span class="quiet">No tags</span>';
    const elsewhere = total === 1 ? state.label.changes.filter((c) => c.target === 'photo' && c.id === ps[0].id && c.field.startsWith('tags_') && !inDraft(c)) : [];
    $('tag-note').textContent = elsewhere.length ? 'In other batches of yours: ' +
      elsewhere.map((c) => (c.field === 'tags_add' ? '+' + c.to : '−' + c.from) + ' (' + batchName(c.batch) + ')').join(', ') : '';
  }

  function fillSuggestions() {
    $('tag-suggest').innerHTML = state.suggest.tags.map((t) =>
      '<option value="' + esc(t.label) + '" label="' + plural(t.count, 'photo') + '"></option>').join('');
    $('credit-names').innerHTML = state.suggest.credits.map((n) => '<option value="' + esc(n) + '"></option>').join('');
  }

  // ------------------------------------------------------------- editing

  function setError(key, msg) { state.errors[key] = msg; updateStatuses(); }

  // Saved for every selected photo at once. The ids are taken when the field
  // is left, so a save stays with the photos it was typed for.
  function saveField(f, to) {
    const ps = selectedPhotos(), ids = ps.map((p) => p.id), album = state.album.id;
    return send(skey(ps, f), () => post('/api/changes', { target: 'photo', album: album, ids: ids, field: f, to: to }));
  }

  function onEdit(t) {
    const ps = selectedPhotos();
    if (!ps.length) return;
    const box = t.closest('.field');
    const f = box.dataset.field;
    const K = (name) => skey(ps, name);
    const part = (name) => box.querySelector('[data-part="' + name + '"]');
    switch (t.dataset.edit) {
      case 'text': {
        const v = t.value.trim();
        saveField(f, f === 'item' ? (v || null) : v);
        break;
      }
      case 'date': {
        const g = part('gran').value, text = part('text');
        if (g === '') { text.value = ''; text.disabled = true; saveField('date_taken', null); break; }
        text.disabled = false;
        text.placeholder = SHAPE[g];
        if (t === part('gran') && text.value.trim().length > SHAPE[g].length) text.value = text.value.trim().slice(0, SHAPE[g].length);
        if (!text.value.trim()) { text.focus(); setError(K('date_taken'), 'Type the date as ' + SHAPE[g] + '.'); break; }
        saveField('date_taken', { date: text.value.trim(), granularity: +g });
        break;
      }
      case 'credit': {
        const type = part('type').value, name = part('name');
        if (!type) { name.value = ''; name.disabled = true; saveField('credit', null); break; }
        name.disabled = false;
        name.placeholder = 'Name';
        if (!name.value.trim()) { name.focus(); setError(K('credit'), 'Who is it credited to?'); break; }
        saveField('credit', { type: type, name: name.value.trim() });
        break;
      }
      case 'history': {
        const choice = part('choice').value, note = part('note');
        note.hidden = choice !== 'other';
        if (!choice) { note.value = ''; saveField(f, null); break; }
        if (choice === 'other') {
          if (!note.value.trim()) { note.focus(); setError(K(f), 'Say what “other” is.'); break; }
          saveField(f, { choice: choice, note: note.value.trim() });
          break;
        }
        note.value = '';
        saveField(f, { choice: choice, note: '' });
        break;
      }
      case 'note': {
        const album = state.album.id, text = t.value, id = ps[0].id;
        send(K('note'), () => post('/api/notes', { target: 'photo', album: album, id: id, text: text }));
        break;
      }
    }
  }

  // Add or remove a tag on every selected photo it applies to.
  function tagAction(tag, action) {
    const ps = selectedPhotos(), ids = ps.map((p) => p.id), album = state.album.id;
    return send(skey(ps, 'tags'), () => post('/api/tags', { album: album, ids: ids, tag: tag, action: action }));
  }
  function addTag() {
    const input = $('tag-input'), tag = input.value.trim();
    if (!tag) return;
    input.value = '';
    $('tag-note').textContent = '';
    tagAction(tag, 'add').then((res) => {
      if (!res && !input.value) input.value = tag;   // it didn't save: keep what was typed
    });
  }

  // Take a field's changes out of the draft, for every selected photo that has one.
  function undo(key) {
    const keys = key.startsWith('multi/')
      ? selectedPhotos().map((p) => 'photo/' + p.id + '/' + key.slice(6)).filter(draftChange)
      : [key];
    const first = (state.byKey[keys[0]] || []).find((x) => x.batch === state.label.current) || (state.byKey[keys[0]] || [])[0];
    if (!first) return;
    send(key, () => api('/api/changes?' + keys.map((k) => 'key=' + encodeURIComponent(k)).join('&') +
      '&batch=' + encodeURIComponent(first.batch), { method: 'DELETE' }), key.startsWith('album/') ? drawAlbumEdit : drawDetails);
  }

  // ------------------------------------------------------ the batch bar

  // One change in words, for the batch list: "Roof work, date: March 1993".
  function describeChange(c) {
    const p = c.target === 'photo' ? state.photos.find((x) => x.id === c.id) : null;
    const where = c.target === 'album' ? 'The album' : (p && p.title) || 'Photo …' + c.id.slice(-4);
    const what = c.field === 'tags_add' ? 'add tag ' + c.to : c.field === 'tags_remove' ? 'remove tag ' + c.from
      : FIELD_NAMES[c.field] + ': ' + shown(c.field, c.to);
    return where + ', ' + what;
  }

  // The batch you're editing sits in the header; "My batches" opens the full
  // list in a bar below it.
  function drawBatchBar() {
    const bar = $('batchbar'), now = $('batch-now');
    if (!canLabel()) { bar.hidden = true; now.hidden = true; return; }
    const openChanges = new Set(Array.from(bar.querySelectorAll('details.changes[open]')).map((d) => d.dataset.batch));
    const L = state.label, cur = L.batches.find((b) => b.id === L.current);
    const btn = (b, what, text) => '<button type="button" class="button" data-batch="' + esc(b.id) + '" data-do="' + what + '">' + text + '</button>';
    const line = (b) => {
      const counts = Object.entries(b.counts).map(([k, n]) => n + ' ' + (STATE_WORDS[k] || k)).join(', ');
      const chs = L.changes.filter((c) => c.batch === b.id);
      const reviewed = b.status !== 'draft';
      const buttons = (b.status === 'draft' && b.id !== L.current ? btn(b, 'continue', 'Continue editing') : '') +
        (b.status === 'draft' && b.count ? btn(b, 'submit', 'Submit') : '') +
        (b.status !== 'draft' && b.status !== 'applied' ? btn(b, 'reopen', 'Reopen') : '') +
        (b.status !== 'withdrawn' && b.status !== 'applied' ? btn(b, 'rename', 'Rename') + btn(b, 'withdraw', 'Withdraw') : btn(b, 'rename', 'Rename'));
      return '<li class="batch' + (b.status === 'withdrawn' ? ' withdrawn' : '') + '"><div class="line"><strong>' + esc(b.label || b.id) + '</strong>' +
        '<span class="chip' + (b.status === 'draft' ? ' draft' : '') + '">' + esc(STATUS[b.status] || b.status) + (b.id === L.current ? ', editing' : '') + '</span>' +
        '<span class="quiet">' + plural(b.count, 'change') + (reviewed && counts ? ': ' + esc(counts) : '') + '</span>' +
        '<span class="actions-row">' + buttons + '</span></div>' +
        b.requests.map((r) => '<p class="note"><strong>' + esc(r.by) + '</strong> asks for changes: ' + esc(r.note) + '</p>').join('') +
        chs.filter((c) => c.note).map((c) => '<p class="note"><strong>' + esc(c.by) + '</strong> ' + esc((STATE_WORDS[c.state] || c.state)) + ' ' + esc(describeChange(c)) + ': ' + esc(c.note) + '</p>').join('') +
        (chs.length ? '<details class="changes" data-batch="' + esc(b.id) + '"' + (openChanges.has(b.id) ? ' open' : '') + '><summary>Show ' + plural(chs.length, 'change') + '</summary><ul>' +
          chs.map((c) => '<li>' + esc(describeChange(c)) + (reviewed ? ' <span class="chip state-' + esc(c.state) + '">' + esc(STATE_WORDS[c.state] || c.state) + '</span>' : '') + '</li>').join('') +
          '</ul></details>' : '') + '</li>';
    };
    const name = cur ? esc(cur.label || cur.id) : '';
    now.hidden = false;
    // The batch's name is the button that opens the list of all your batches.
    const list = (inner, title) => '<button type="button" class="button batch-pick" data-do="list" aria-controls="batchbar" aria-expanded="' +
      state.batchListOpen + '" title="' + title + '">' + inner + '<span aria-hidden="true">▾</span></button>';
    const all = 'Show all your batches (' + L.batches.length + ')';
    now.innerHTML = (cur
        ? '<span class="quiet">Editing</span>' +
          list('<strong>' + name + '</strong><span class="quiet">' + plural(cur.count, 'change') + '</span>', name + '. ' + all) +
          (cur.count ? btn(cur, 'submit', 'Submit for review') : '')
        : '<span class="quiet nodraft">No draft yet. Your first edit starts one, named after the album.</span>' +
          (L.batches.length ? list('My batches (' + L.batches.length + ')', all) : '')) +
      '<button type="button" class="button" data-do="new">Start a new batch</button>';
    bar.hidden = !(state.batchListOpen && L.batches.length);
    bar.innerHTML = L.batches.length ? '<ul>' + L.batches.map(line).join('') + '</ul>' : '';
  }

  function batchAction(bid, what) {
    const b = state.label.batches.find((x) => x.id === bid);
    let request;
    if (what === 'list') { state.batchListOpen = !state.batchListOpen; drawBatchBar(); return; }
    if (what === 'new') {
      const name = prompt('Name the new batch', state.album ? state.album.title : '');
      if (name === null) return;
      request = () => post('/api/batches', { label: name });
    } else if (what === 'rename') {
      const name = prompt('Rename this batch', b.label || '');
      if (name === null) return;
      request = () => post('/api/batches/' + encodeURIComponent(bid) + '/rename', { label: name });
    } else {
      if (what === 'submit' && !confirm('Submit “' + (b.label || b.id) + '” (' + plural(b.count, 'change') + ') for review?\nYou can reopen it later.')) return;
      if (what === 'withdraw' && !confirm('Withdraw “' + (b.label || b.id) + '”? Reviewers will no longer see it. You can reopen it later.')) return;
      request = () => post('/api/batches/' + encodeURIComponent(bid) + '/' + what);
    }
    send('batch', request, () => { drawDetails(); drawAlbumEdit(); }).then(() => {
      if (state.errors.batch) { showProblem(new Error(state.errors.batch)); delete state.errors.batch; }
      else showProblem(null);
    });
  }

  // ------------------------------------------------------- the album panel

  // Edit the album's own title, description and credit, and put a credit and
  // history on all of its photos at once. It opens in the right-hand column in
  // place of the photo details; Done, Esc or picking a photo brings them back.
  function drawAlbumEdit() {
    const box = $('album-edit');
    $('album-edit-toggle').setAttribute('aria-expanded', String(state.albumEditing));
    const open = state.albumEditing && state.album && canLabel();
    $('details').hidden = !!open;
    if (!open) { box.hidden = true; box.innerHTML = ''; return; }
    const a = state.album, K = (f) => 'album/' + a.id + '/' + f;
    const field = (label, f, control) => '<div class="field" data-field="' + f + '"><span class="lbl">' + label + '</span>' +
      control + '<p class="status" data-status="' + K(f) + '" aria-live="polite"></p></div>';
    const opts = (pairs, cur) => pairs.map(([v, l]) => '<option value="' + esc(v) + '"' + (String(v) === String(cur) ? ' selected' : '') + '>' + esc(l) + '</option>').join('');
    const c = albumValue('credit');
    const types = Object.entries(state.config.credit_types);
    const apHistory = Object.entries(state.config.history).map(([f, h]) =>
      '<div class="field"><span class="lbl">' + esc(h.label) + '</span><div class="row"><select id="ap-' + f + '" data-apply="' + f + '" aria-label="' + esc(h.label) + '">' +
      '<option value="">Leave as it is</option>' + opts(Object.entries(h.choices)) + '</select>' +
      '<input type="text" id="ap-' + f + '-note" placeholder="What is it?" aria-label="' + esc(h.label) + ' (other)" hidden></div></div>').join('');
    box.hidden = false;
    box.innerHTML = '<div class="photo-head panel-head"><div><h2>Edit album</h2>' +
      '<p class="name">' + esc(albumValue('title') || 'No title') + '</p></div>' +
      '<button type="button" class="button" id="album-done" title="Back to the photo (Esc)">Done</button></div>' +
      '<section aria-label="About the album">' +
      '<h3 class="group">About this album</h3>' +
      field('Title', 'title', '<input type="text" data-aedit="text" aria-label="Album title" value="' + esc(albumValue('title')) + '">') +
      field('Description', 'description', '<textarea rows="3" data-aedit="text" aria-label="Album description">' + esc(albumValue('description')) + '</textarea>') +
      field('Credit', 'credit',
        '<div class="row"><select data-aedit="credit" data-part="type" aria-label="Credit type"><option value="">No credit</option>' + opts(types, c && c.type) + '</select>' +
        '<input type="text" data-aedit="credit" data-part="name" list="credit-names" aria-label="Credit name" placeholder="Name" value="' + esc(c ? c.name : '') + '"' + (c ? '' : ' disabled') + '></div>') +
      '</section><section aria-label="Apply to every photo">' +
      '<h3 class="group">Apply to all ' + plural(state.photos.length, 'photo') + '</h3>' +
      '<p class="quiet">Sets these on every photo as ordinary changes you can still undo one by one. Photos that already have a value keep it.</p>' +
      '<div class="field"><span class="lbl">Credit</span><div class="row"><select id="ap-credit-type" aria-label="Credit type for all photos"><option value="">Leave as it is</option>' + opts(types, c && c.type) + '</select>' +
      '<input type="text" id="ap-credit-name" list="credit-names" placeholder="Name" aria-label="Credit name for all photos" value="' + esc(c ? c.name : '') + '"></div></div>' +
      '<div class="inline-fields">' + apHistory + '</div>' +
      '<label class="check"><input type="checkbox" id="ap-overwrite"> Replace values photos already have</label>' +
      '<p class="apply-row"><button type="button" class="button" id="apply-go">Apply to ' + plural(state.photos.length, 'photo') + '</button>' +
      '<span class="apply-result" id="apply-result" role="status"></span></p></section>' + albumKeysHelp();
    updateStatuses();
  }

  function albumKeysHelp() {
    return '<p class="keys">In a field, <kbd>Esc</kbd> saves it and goes back to the photos. ' +
      'Elsewhere in this panel, <kbd>Esc</kbd> closes it. Picking a photo closes it too.</p>';
  }

  function setAlbumEditing(on, focus) {
    if (state.albumEditing === on) return;
    const hadFocus = $('album-edit').contains(document.activeElement);
    state.albumEditing = on;
    drawAlbumEdit();
    if (on && focus) { const first = $('album-edit').querySelector('input, textarea'); if (first) first.focus(); }
    // Focus mustn't stay on something now hidden.
    if (!on && hadFocus) $('album-edit-toggle').focus();
  }

  function onAlbumEdit(t) {
    const box = t.closest('.field'), f = box.dataset.field, a = state.album;
    const part = (name) => box.querySelector('[data-part="' + name + '"]');
    const save = (field, to) => send('album/' + a.id + '/' + field, () =>
      post('/api/changes', { target: 'album', album: a.id, id: a.id, field: field, to: to }));
    if (t.dataset.aedit === 'text') { save(f, t.value.trim()); return; }
    const type = part('type').value, name = part('name');
    if (!type) { name.value = ''; name.disabled = true; save('credit', null); return; }
    name.disabled = false;
    if (!name.value.trim()) { name.focus(); setError('album/' + a.id + '/credit', 'Who is it credited to?'); return; }
    save('credit', { type: type, name: name.value.trim() });
  }

  function applyToAlbum() {
    const out = $('apply-result'), fields = {};
    const say = (msg) => { out.textContent = msg; };
    const type = $('ap-credit-type').value, name = $('ap-credit-name').value.trim();
    if (type) {
      if (!name) { say('Who is the credit for?'); return; }
      fields.credit = { type: type, name: name };
    }
    for (const f of Object.keys(state.config.history)) {
      const choice = $('ap-' + f).value, note = $('ap-' + f + '-note').value.trim();
      if (!choice) continue;
      if (choice === 'other' && !note) { say('Say what “other” is for ' + state.config.history[f].label.toLowerCase() + '.'); return; }
      fields[f] = { choice: choice, note: choice === 'other' ? note : '' };
    }
    if (!Object.keys(fields).length) { say('Choose a credit or something under “Where it came from” to apply.'); return; }
    const album = state.album.id, overwrite = $('ap-overwrite').checked;
    say('Applying…');
    send('apply', () => post('/api/apply-to-album', { album: album, fields: fields, overwrite: overwrite }), drawDetails).then((res) => {
      if (!res) { say(state.errors.apply || 'That did not save.'); delete state.errors.apply; return; }
      say(Object.entries(res.applied).map(([f, r]) => (f === 'credit' ? 'Credit' : state.config.history[f].label) + ': set on ' + r.set +
        (r.kept ? ', ' + r.kept + ' kept their own' : '') + (r.same ? ', ' + r.same + ' already had it' : '') + '.').join(' '));
    });
  }

  // -------------------------------------------------------------- viewer

  function openViewer() {
    const p = state.photos.find((x) => x.id === state.selected);
    if (!p) return;
    $('viewer-img').src = p.large;
    $('viewer-img').alt = p.title || 'Photo';
    $('viewer').hidden = false;
    $('viewer-close').focus();
  }
  function closeViewer() {
    $('viewer').hidden = true;
    $('viewer-img').removeAttribute('src');
    $('grid').focus();
  }

  // ------------------------------------------------------------ keyboard

  function columns() {
    return getComputedStyle($('grid')).gridTemplateColumns.split(' ').length;
  }

  function move(step, extend) {
    const photos = visiblePhotos();
    if (!photos.length) return;
    const i = photos.findIndex((p) => p.id === state.selected);
    const next = i < 0 ? 0 : Math.max(0, Math.min(photos.length - 1, i + step));
    if (extend && canLabel()) selectRange(photos[next].id, true);
    else select(photos[next].id, true);
  }

  function nextNeedingInfo() {
    const photos = visiblePhotos();
    const i = photos.findIndex((p) => p.id === state.selected);
    for (let k = 1; k <= photos.length; k++) {
      const p = photos[(i + k + photos.length) % photos.length];
      if (counted(p).length) { select(p.id, true); return; }
    }
  }

  // Esc in a field leaves it, which saves it, and goes back to the photos so
  // the arrow keys and N work again. Tab from the edit panel's last control
  // does the same instead of leaving the page.
  function backToGrid(e) {
    const t = e.target, box = e.currentTarget;
    if (e.key === 'Escape' && t.matches('input, textarea, select')) {
      e.preventDefault();
      t.blur();   // fires "change", which saves
      // A save that needs one more thing (a date, a credit's name) puts the
      // cursor in that box; leave it there.
      if (!document.activeElement || document.activeElement === document.body) $('grid').focus({ preventScroll: true });
    } else if (e.key === 'Tab' && !e.shiftKey && !e.altKey) {
      const all = Array.from(box.querySelectorAll('a[href], button, input, select, textarea'))
        .filter((x) => !x.disabled && x.offsetParent);
      if (t === all[all.length - 1]) { e.preventDefault(); $('grid').focus({ preventScroll: true }); }
    }
  }

  // -------------------------------------------- hiding the album list

  // Hidden, the list folds to a thin "Albums" strip and the photos get its
  // room. The choice is kept in this browser.
  //
  // In narrow windows (1150px and under) the list always starts folded and
  // isn't remembered. Opened, it lies over the photos (or, under 760px, above
  // them), and closes again once an album is picked, on Esc, or on a click
  // outside it.
  const ALBUMS_KEY = 'labeler.albumsHidden';
  const NARROW = window.matchMedia('(max-width: 1150px)');
  const albumsHidden = () => document.querySelector('.layout').classList.contains('albums-hidden');
  const albumsOver = () => !albumsHidden() && getComputedStyle($('albums')).position === 'absolute';
  function storedHidden() {
    try { return !!localStorage.getItem(ALBUMS_KEY); } catch (err) { return false; }
  }
  function setAlbumsHidden(hidden, focusSearch) {
    const hadFocus = $('albums').contains(document.activeElement);
    document.querySelector('.layout').classList.toggle('albums-hidden', hidden);
    if (!NARROW.matches) {
      try { localStorage.setItem(ALBUMS_KEY, hidden ? '1' : ''); } catch (err) { /* private browsing: just don't remember */ }
    }
    if (hidden && hadFocus) $('albums-show').focus();   // focus mustn't stay on something now hidden
    if (!hidden && focusSearch) $('album-search').focus();
  }
  // After picking an album in a narrow window, fold the list and go to the photos.
  function doneWithAlbums() {
    if (!NARROW.matches) return;
    setAlbumsHidden(true);
    $('grid').focus({ preventScroll: true });
  }
  function fitAlbums() { setAlbumsHidden(NARROW.matches || storedHidden()); }

  document.addEventListener('keydown', (e) => {
    if (!L.isTab('label') || e.defaultPrevented) return;   // already handled, e.g. Esc closing the album panel
    if (e.target.closest('input, textarea, select') || e.altKey) return;
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'a' && state.album && $('viewer').hidden && canLabel()) {
      selectAll(); e.preventDefault(); return;
    }
    if (e.metaKey || e.ctrlKey) return;
    if (e.key === '/' && $('viewer').hidden) { setAlbumsHidden(false, true); e.preventDefault(); return; }
    if (e.key === '[' && $('viewer').hidden) { setAlbumsHidden(!albumsHidden()); e.preventDefault(); return; }
    if (!$('viewer').hidden) {
      if (e.key === 'Escape') { closeViewer(); e.preventDefault(); }
      return;
    }
    const keys = {
      ArrowLeft: () => move(-1, e.shiftKey), ArrowRight: () => move(1, e.shiftKey),
      ArrowUp: () => move(-columns(), e.shiftKey), ArrowDown: () => move(columns(), e.shiftKey),
      Enter: openViewer, n: nextNeedingInfo, N: nextNeedingInfo,
      Escape: () => { if (state.selection.size > 1) select(state.selected); },
    };
    if (e.target.closest('button, a') && e.key === 'Enter') return;
    if (keys[e.key] && state.album) { keys[e.key](); e.preventDefault(); }
  });

  // -------------------------------------------------------------- clicks

  $('album-list').addEventListener('click', (e) => {
    const b = e.target.closest('[data-album]');
    if (!b) return;
    openAlbum(b.dataset.album);
    doneWithAlbums();
  });
  // Esc on the list (not in the search box, which has its own) folds it in a narrow window.
  $('albums').addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !NARROW.matches || albumsHidden() || e.target.id === 'album-search') return;
    setAlbumsHidden(true);
    e.preventDefault();
  });
  // A click outside the list while it lies over the photos closes it.
  document.addEventListener('pointerdown', (e) => {
    if (albumsOver() && !$('albums').contains(e.target)) setAlbumsHidden(true);
  });
  // Album search: narrows the list as you type. Enter opens the first match;
  // Escape clears the search and goes back to the photos.
  $('album-search').addEventListener('input', (e) => {
    state.albumQuery = e.target.value.trim();
    drawAlbums();
  });
  $('album-search').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      const first = shownAlbums()[0];
      if (first) { openAlbum(first.id); $('grid').focus(); doneWithAlbums(); }
      e.preventDefault();
    } else if (e.key === 'Escape') {
      e.target.value = '';
      state.albumQuery = '';
      drawAlbums();
      $('grid').focus();
      if (NARROW.matches) setAlbumsHidden(true);
      e.preventDefault();
    } else if (e.key === 'ArrowDown') {
      const b = document.querySelector('#album-list .album');
      if (b) { b.focus(); e.preventDefault(); }
    }
  });

  $('filters').addEventListener('click', (e) => {
    const b = e.target.closest('[data-filter]');
    if (!b) return;
    state.filter = b.dataset.filter;
    drawFilters();
    drawGrid();
    drawSelbar();
  });
  $('grid').addEventListener('click', (e) => {
    const m = e.target.closest('[data-photo]');
    if (!m) return;
    const id = m.dataset.photo;
    if (canLabel() && (e.target.closest('[data-pick]') || e.metaKey || e.ctrlKey)) toggle(id);
    else if (canLabel() && e.shiftKey) selectRange(id);
    else select(id);
    $('grid').focus();
  });
  $('grid').addEventListener('dblclick', (e) => { if (e.target.closest('[data-photo]')) openViewer(); });
  $('details').addEventListener('click', (e) => {
    if (e.target.closest('#preview')) { openViewer(); return; }
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.undo) undo(t.dataset.undo);
    else if (t.dataset.tagAdd) tagAction(t.dataset.tagAdd, 'add');
    else if (t.dataset.tagRemove) tagAction(t.dataset.tagRemove, 'remove');
    else if (t.dataset.sel === 'clear') select(state.selected);
    else if (t.id === 'tag-add') addTag();
  });
  $('details').addEventListener('change', (e) => { if (e.target.dataset.edit) onEdit(e.target); });
  $('details').addEventListener('keydown', (e) => {
    if (e.target.id === 'tag-input' && e.key === 'Enter') { addTag(); e.preventDefault(); return; }
    backToGrid(e);
  });
  $('album-edit').addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !e.target.matches('input, textarea, select')) { setAlbumEditing(false); e.preventDefault(); return; }
    backToGrid(e);
  });
  $('albums-show').addEventListener('click', () => setAlbumsHidden(false, true));
  $('albums-hide').addEventListener('click', () => setAlbumsHidden(true));
  $('details').addEventListener('input', (e) => {
    if (e.target.hasAttribute('data-grow')) grow(e.target);
    if (e.target.id !== 'tag-input') return;
    const typed = e.target.value.trim(), norm = normTag(typed);
    $('tag-note').textContent = norm && norm !== typed ? 'Kept as “' + norm + '”: the site ignores spaces, capitals and punctuation in tags.' : '';
  });
  $('selbar').addEventListener('click', (e) => {
    const b = e.target.closest('[data-sel]');
    if (!b) return;
    if (b.dataset.sel === 'all') selectAll();
    else select(null);
  });
  const onBatchClick = (e) => {
    const b = e.target.closest('[data-do]');
    if (b) batchAction(b.dataset.batch, b.dataset.do);
  };
  $('batchbar').addEventListener('click', onBatchClick);
  $('batch-now').addEventListener('click', onBatchClick);
  $('album-edit-toggle').addEventListener('click', () => setAlbumEditing(!state.albumEditing, true));
  $('album-edit').addEventListener('change', (e) => {
    const t = e.target;
    if (t.dataset.aedit) onAlbumEdit(t);
    else if (t.dataset.apply) $('ap-' + t.dataset.apply + '-note').hidden = t.value !== 'other';
  });
  $('album-edit').addEventListener('click', (e) => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.undo) undo(t.dataset.undo);
    else if (t.id === 'apply-go') applyToAlbum();
    else if (t.id === 'album-done') setAlbumEditing(false);
  });
  $('viewer-close').addEventListener('click', closeViewer);
  $('viewer').addEventListener('click', (e) => { if (e.target === $('viewer')) closeViewer(); });

  // ---------------------------------------------------------------- start

  function loadAlbums(refresh) {
    return api('/api/albums' + (refresh ? '?refresh=1' : '')).then((data) => {
      state.albums = data.albums;
      drawAlbums();
      showProblem(null);
    }).catch(showProblem);
  }

  // Loads once, the first time the screen is shown; after that, showing it
  // again opens the album in the address if it's a different one.
  let started = null;
  function start(params) {
    state.config = L.app.config;
    state.session = L.app.session;
    return Promise.all([api('/api/label-state'),
      api('/api/suggestions').catch(() => ({ tags: [], credits: [] }))]).then(([label, suggest]) => {
      state.suggest = suggest;
      applyLabel(label.label);
      fillSuggestions();
      drawBatchBar();
      return loadAlbums(false);
    }).then(() => {
      const first = params.get('album') || (state.albums[0] && state.albums[0].id);
      if (first) return openAlbum(first, { photo: params.get('photo') });
    }).catch(showProblem);
  }

  L.view('label', {
    show(params) {
      if (!started) { started = start(params); return; }
      started.then(() => {
        const album = params.get('album');
        if (album && (!state.album || album !== state.album.id)) openAlbum(album, { photo: params.get('photo') });
        else writeHash();   // coming back from another screen: put the album back in the address
      });
    },
    reload() {
      return loadAlbums(true).then(() => state.album && openAlbum(state.album.id, { photo: state.selected, keepFilter: true }));
    },
  });

  fitAlbums();
  NARROW.addEventListener('change', fitAlbums);   // the window crossed 1150px

  // The sticky toolbar's height, for the grid's scroll padding (see app.css).
  const toolbar = document.querySelector('.toolbar');
  new ResizeObserver(() => {
    document.querySelector('.table').style.setProperty('--toolbar-h', toolbar.offsetHeight + 'px');
  }).observe(toolbar);
})(window.Labeler);

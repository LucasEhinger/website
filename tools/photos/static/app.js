// The photo labeling tool's page. Read-only for now (phase 2): browse albums
// and photos and see what each is missing. Everything comes from the local
// server (labeler.py), which reads Flickr.
'use strict';
(function () {
  const $ = (id) => document.getElementById(id);
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
                  'August', 'September', 'October', 'November', 'December'];

  const state = {
    config: null,
    albums: [],
    album: null,      // the open album
    photos: [],       // its photos
    filter: 'all',    // 'all', 'any' (needs info), or a kind of missing info
    selected: null,   // id of the selected photo
    fetchedAt: null,  // when the album list was read from Flickr
    albumQuery: '',   // what's typed in the album search
  };

  // ------------------------------------------------------------- helpers

  function api(path) {
    return fetch(path).then((r) => r.json().then((body) => {
      if (!r.ok) throw new Error(body.error || r.statusText);
      return body;
    }));
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, (c) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  }

  function showProblem(err) {
    const p = $('problem');
    if (!err) { p.hidden = true; return; }
    p.textContent = err.message || String(err);
    p.hidden = false;
  }

  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many || one + 's'); }

  function ago(seconds) {
    if (!seconds) return '';
    const mins = Math.round((Date.now() / 1000 - seconds) / 60);
    if (mins < 1) return 'Loaded from Flickr just now';
    if (mins < 60) return 'Loaded from Flickr ' + plural(mins, 'minute') + ' ago';
    return 'Loaded from Flickr ' + plural(Math.round(mins / 60), 'hour') + ' ago';
  }

  function dateText(d) {
    if (!d) return '';
    const [y, m, day] = d.date.split('-');
    if (d.granularity === 8) return 'circa ' + y;
    if (d.granularity === 6) return y;
    if (d.granularity === 4) return MONTHS[+m - 1] + ' ' + y;
    return +day + ' ' + MONTHS[+m - 1] + ' ' + y;
  }

  function creditText(c) {
    return c ? state.config.credit_types[c.type] + ' ' + c.name : '';
  }

  function tagLabel(t) { return state.config.tag_labels[t] || t; }

  const counted = (p) => p.missing.filter((m) => state.config.counted.includes(m));
  const isUntitledAlbum = (a) => a.missing.includes('title');

  // --------------------------------------------------------- the address

  // #album=<id>&photo=<id>, so a reload comes back to the same place.
  function readHash() {
    const h = new URLSearchParams(location.hash.slice(1));
    return { album: h.get('album'), photo: h.get('photo') };
  }
  function writeHash() {
    const h = new URLSearchParams();
    if (state.album) h.set('album', state.album.id);
    if (state.selected) h.set('photo', state.selected);
    history.replaceState(null, '', '#' + h.toString());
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
    state.selected = opts.photo || null;
    if (!opts.keepFilter) state.filter = 'all';
    drawAlbums();
    $('album-title').textContent = 'Loading…';
    $('grid').innerHTML = '';
    return api('/api/albums/' + encodeURIComponent(id) + (opts.refresh ? '?refresh=1' : '')).then((data) => {
      if (state.album.id !== id) return;   // another album was picked meanwhile
      state.album = Object.assign({}, a, data.album);
      state.photos = data.photos;
      if (state.selected && !state.photos.some((p) => p.id === state.selected)) state.selected = null;
      drawAlbumHead();
      drawGrid();
      drawDetails();
      writeHash();
      showProblem(null);
    }).catch(showProblem);
  }

  function drawAlbumHead() {
    const a = state.album;
    const title = $('album-title');
    title.textContent = a.title || 'No title';
    title.className = isUntitledAlbum(a) ? 'untitled' : '';
    const facts = [];
    if (a.description) facts.push(esc(a.description));
    if (a.credit) facts.push(esc(creditText(a.credit)) + '.');
    facts.push('<a href="' + esc(a.flickr_url) + '" target="_blank" rel="noopener">Album on Flickr</a>');
    $('album-facts').innerHTML = facts.join(' ');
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

  function drawGrid() {
    const photos = visiblePhotos();
    $('grid').innerHTML = photos.map((p) => {
      const miss = counted(p);
      const all = p.missing.map((m) => state.config.missing[m].toLowerCase());
      return '<div class="photo" role="option" id="photo-' + esc(p.id) + '" data-photo="' + esc(p.id) + '"' +
        ' aria-selected="' + (p.id === state.selected) + '"' +
        (all.length ? ' title="Missing: ' + esc(all.join(', ')) + '"' : '') + '>' +
        '<img src="' + esc(p.thumb) + '" alt="" loading="lazy">' +
        '<span class="caption">' + esc(p.title || dateText(p.date_taken) || 'No title') + '</span>' +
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

  function select(id, scroll) {
    state.selected = id;
    document.querySelectorAll('.photo').forEach((m) =>
      m.setAttribute('aria-selected', String(m.dataset.photo === id)));
    const el = id && $('photo-' + id);
    if (el) {
      $('grid').setAttribute('aria-activedescendant', el.id);
      if (scroll) el.scrollIntoView({ block: 'nearest' });
    }
    drawDetails();
    writeHash();
  }

  // ------------------------------------------------------------- details

  function drawDetails() {
    const p = state.photos.find((x) => x.id === state.selected);
    const box = $('details');
    if (!p) {
      box.innerHTML = '<p class="hint">Select a photo to see what\'s known about it.</p>' + keysHelp();
      return;
    }
    const none = '<span class="none">Missing</span>';
    const miss = p.missing.map((m) => state.config.missing[m].toLowerCase());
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

    box.innerHTML =
      '<button type="button" class="preview" id="preview" aria-label="Show larger">' +
        '<img src="' + esc(p.medium) + '" alt=""></button>' +
      '<h2' + (p.title ? '' : ' class="untitled"') + '>' + esc(p.title || 'No title') + '</h2>' +
      (miss.length ? '<p class="needs">Missing: ' + esc(miss.join(', ')) + '</p>' : '') +
      '<dl class="facts">' + rows.map(([k, v]) => '<dt>' + k + '</dt><dd>' + v + '</dd>').join('') + '</dl>' +
      '<h3 class="section-head">Where it came from</h3>' +
      '<dl class="facts">' + hist.map(([k, v]) => '<dt>' + esc(k) + '</dt><dd>' + v + '</dd>').join('') + '</dl>' +
      '<p class="actions"><a class="button" href="' + esc(p.flickr_url) + '" target="_blank" rel="noopener">Open on Flickr</a></p>' +
      keysHelp();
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
    return '<p class="keys"><kbd>←</kbd> <kbd>→</kbd> <kbd>↑</kbd> <kbd>↓</kbd> move between photos, ' +
      '<kbd>Enter</kbd> shows one larger, <kbd>N</kbd> jumps to the next photo that needs info, ' +
      '<kbd>/</kbd> searches albums.</p>';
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

  function move(step) {
    const photos = visiblePhotos();
    if (!photos.length) return;
    const i = photos.findIndex((p) => p.id === state.selected);
    const next = i < 0 ? 0 : Math.max(0, Math.min(photos.length - 1, i + step));
    select(photos[next].id, true);
  }

  function nextNeedingInfo() {
    const photos = visiblePhotos();
    const i = photos.findIndex((p) => p.id === state.selected);
    for (let k = 1; k <= photos.length; k++) {
      const p = photos[(i + k + photos.length) % photos.length];
      if (counted(p).length) { select(p.id, true); return; }
    }
  }

  document.addEventListener('keydown', (e) => {
    if (e.target.closest('input, textarea, select') || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === '/' && $('viewer').hidden) { $('album-search').focus(); e.preventDefault(); return; }
    if (!$('viewer').hidden) {
      if (e.key === 'Escape') { closeViewer(); e.preventDefault(); }
      return;
    }
    const keys = {
      ArrowLeft: () => move(-1), ArrowRight: () => move(1),
      ArrowUp: () => move(-columns()), ArrowDown: () => move(columns()),
      Enter: openViewer, n: nextNeedingInfo, N: nextNeedingInfo,
    };
    if (e.target.closest('button, a') && e.key === 'Enter') return;
    if (keys[e.key] && state.album) { keys[e.key](); e.preventDefault(); }
  });

  // -------------------------------------------------------------- clicks

  $('album-list').addEventListener('click', (e) => {
    const b = e.target.closest('[data-album]');
    if (b) openAlbum(b.dataset.album);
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
      if (first) { openAlbum(first.id); $('grid').focus(); }
      e.preventDefault();
    } else if (e.key === 'Escape') {
      e.target.value = '';
      state.albumQuery = '';
      drawAlbums();
      $('grid').focus();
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
  });
  $('grid').addEventListener('click', (e) => {
    const m = e.target.closest('[data-photo]');
    if (m) { select(m.dataset.photo); $('grid').focus(); }
  });
  $('grid').addEventListener('dblclick', (e) => { if (e.target.closest('[data-photo]')) openViewer(); });
  $('details').addEventListener('click', (e) => { if (e.target.closest('#preview')) openViewer(); });
  $('viewer-close').addEventListener('click', closeViewer);
  $('viewer').addEventListener('click', (e) => { if (e.target === $('viewer')) closeViewer(); });

  $('reload').addEventListener('click', () => {
    const b = $('reload');
    b.disabled = true;
    b.textContent = 'Reloading…';
    loadAlbums(true).then(() => state.album && openAlbum(state.album.id, { photo: state.selected, keepFilter: true }))
      .finally(() => { b.disabled = false; b.textContent = 'Reload from Flickr'; });
  });

  // ---------------------------------------------------------------- start

  function loadAlbums(refresh) {
    return api('/api/albums' + (refresh ? '?refresh=1' : '')).then((data) => {
      state.albums = data.albums;
      state.fetchedAt = data.fetched_at;
      $('loaded').textContent = ago(data.fetched_at);
      drawAlbums();
      showProblem(null);
    }).catch(showProblem);
  }

  Promise.all([api('/api/config'), api('/api/session')]).then(([config, session]) => {
    state.config = config;
    const roles = { label: 'label', review: 'review', apply: 'apply to Flickr' };
    $('who').textContent = session.name + ' can ' +
      session.roles.map((r) => roles[r]).join(', ').replace(/, ([^,]*)$/, ' and $1');
    return loadAlbums(false);
  }).then(() => {
    const h = readHash();
    const first = h.album || (state.albums[0] && state.albums[0].id);
    if (first) return openAlbum(first, { photo: h.photo });
  }).catch(showProblem);

  // Keep "Loaded … ago" current.
  setInterval(() => { $('loaded').textContent = ago(state.fetchedAt); }, 60e3);
})();

// The Tags screen: a read-only list of what needs a hand edit to
// _data/photos.yml (or, for recurring notes, perhaps a new choice in the
// tool). The server works it out (labeler.py, /api/housekeeping) from the
// photos on Flickr and the changes suggested in open batches.
'use strict';
(function (L) {
  const { $, api, esc, plural, showProblem } = L;

  let data = null;
  let loading = null;

  function load() {
    if (loading) return loading;
    loading = api('/api/housekeeping')
      .then((r) => { data = r; draw(); })
      .catch((e) => { showProblem(e); if (!data) $('tags-body').innerHTML = '<p class="hint">Couldn’t load the lists.</p>'; })
      .finally(() => { loading = null; });
    return loading;
  }

  // "3 on Flickr · 2 in open batches": the batches may yet be rejected.
  function counts(r) {
    const parts = [];
    if (r.on_flickr) parts.push(plural(r.on_flickr, 'photo') + ' on Flickr');
    if (r.pending) parts.push('<span class="pend">' + r.pending + ' in open batches</span>');
    return parts.join(' · ');
  }

  function section(id, title, why, rows, empty, extra) {
    return '<section class="hk" aria-labelledby="' + id + '">' +
      '<h2 id="' + id + '">' + title + ' <span class="n">' + rows.length + '</span></h2>' +
      '<p class="why">' + why + '</p>' +
      (rows.length ? (extra || '') + '<table><tbody>' + rows.join('') + '</tbody></table>'
                   : '<p class="hint">' + empty + '</p>') +
      '</section>';
  }

  function tagCell(r) {
    const name = r.label || r.typed;
    return '<td class="tagname"><code>' + esc(r.tag) + '</code>' +
      (name ? '<span class="as">' + (r.label ? 'shown as ' : 'typed as ') + '“' + esc(name) + '”</span>' : '') + '</td>';
  }

  function draw() {
    const d = data;
    const ungrouped = d.ungrouped.map((r) => '<tr>' + tagCell(r) + '<td class="c">' + counts(r) + '</td></tr>');
    const unlabeled = d.unlabeled.map((r) => '<tr>' + tagCell(r) + '<td class="c">' + counts(r) + '</td></tr>');
    const notes = d.other_notes.map((n) =>
      '<tr><td class="field">' + esc(n.label) + '</td><td>“' + esc(n.note) + '”</td><td class="c">' + counts(n) + '</td></tr>');

    // Ready to paste under tag_labels: (two spaces in, as in the file).
    const yaml = d.unlabeled.map((r) => '  ' + r.tag + ': ' + r.typed).join('\n');
    const snippet = d.unlabeled.length
      ? '<div class="snippet"><pre id="hk-yaml">' + esc(yaml) + '</pre>' +
        '<button type="button" class="button" id="hk-copy">Copy</button></div>'
      : '';

    $('tags-body').innerHTML =
      '<p class="lede">Nothing here changes by itself: each list needs a hand edit, committed with the site. ' +
      'Counts include changes still waiting for review, which may yet be rejected.</p>' +
      section('hk-ungrouped', 'Tags in no group',
        'The photo page puts these under “More”. To give one a row, add it to a group under <code>tag_groups</code>. ' +
        'Groups now: ' + (d.groups.map(esc).join(', ') || 'none') + '.',
        ungrouped, 'Every tag is in a group.') +
      section('hk-unlabeled', 'Tags that need a display name',
        'Flickr stores tags squashed, so “flume gorge” shows as “flumegorge” unless it has an entry under <code>tag_labels</code>. ' +
        'Paste these in and fix the capitals where needed.',
        unlabeled, 'No tag typed with spaces is missing a display name.', snippet) +
      section('hk-notes', 'Recurring “other” notes',
        'History notes on two or more photos. A note this common may deserve its own choice, which is a change to the tool and the photo page.',
        notes, 'No “other” note appears on more than one photo.');
  }

  $('tags-body').addEventListener('click', (e) => {
    if (!e.target.closest('#hk-copy')) return;
    const btn = e.target.closest('#hk-copy');
    navigator.clipboard.writeText($('hk-yaml').textContent + '\n').then(
      () => { btn.textContent = 'Copied'; setTimeout(() => { btn.textContent = 'Copy'; }, 1500); },
      () => { btn.textContent = 'Select and copy it instead'; });
  });

  L.view('tags', {
    show() { load(); },
    reload() { return api('/api/albums?refresh=1').then(load); },
  });
})(window.Labeler);

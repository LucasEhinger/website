// The Review screen: the batches waiting for a reviewer, and one batch at a
// time, change by change. Each change shows three values: what's on Flickr
// now, what the labeler saw when they wrote it, and what they suggest. A
// reviewer approves, edits, rejects or sends back each change, or clears a
// decision; "accept remaining" and "reject remaining" decide only what's still
// undecided. All of it goes through the server (labeler.py, review routes),
// which checks roles and keeps the record.
'use strict';
(function (L) {
  const { $, api, post, esc, plural, shown, showProblem, FIELD_NAMES, STATUS, STATE_WORDS } = L;

  const state = {
    queue: [],
    bid: null,          // the open batch
    detail: null,       // what the server says about it
    loading: null,      // the batch being read from Flickr
    editing: null,      // the change whose value is being edited
    sending: null,      // the change being sent back (needs a note)
    requesting: false,  // the "request changes" form is open
    errors: {},         // change key (or "batch") -> what went wrong
  };
  const UNDECIDED = ['pending', 'conflict'];

  // ------------------------------------------------------------- loading

  function loadQueue() {
    return api('/api/review').then((r) => {
      state.queue = r.batches;
      drawQueue();
      if (!state.bid) drawBatch();   // its hint depends on whether anything is waiting
    }).catch(showProblem);
  }

  // Opening a batch reads Flickr afresh, so "changed on Flickr since" is right.
  let token = 0;
  function openBatch(bid, refresh) {
    state.bid = bid;
    state.editing = state.sending = null;
    state.requesting = false;
    state.errors = {};
    if (!bid) { state.detail = null; drawQueue(); drawBatch(); return Promise.resolve(); }
    if (!state.detail || state.detail.batch.id !== bid) state.detail = null;
    state.loading = bid;
    const mine = ++token;
    drawQueue();
    drawBatch();
    return api('/api/review/' + encodeURIComponent(bid) + (refresh ? '?refresh=1' : '')).then((d) => {
      if (mine !== token) return;
      state.loading = null;
      state.detail = d;
      drawBatch();
      showProblem(null);
    }).catch((err) => {
      if (mine !== token) return;
      state.loading = null;
      drawBatch();
      showProblem(err);
    });
  }

  // Every write replies with the batch as it now stands.
  function write(path, body, errorKey) {
    const bid = state.bid;
    delete state.errors[errorKey];
    return post('/api/review/' + encodeURIComponent(bid) + path, body).then((d) => {
      if (state.bid !== bid) return d;
      state.detail = d;
      drawBatch();
      loadQueue();
      L.refreshStatus();
      return d;
    }).catch((err) => {
      state.errors[errorKey] = err.message;
      drawBatch();
      return null;
    });
  }

  const decide = (key, decision, value, note) =>
    write('/decide', { decisions: [{ key: key, decision: decision, value: value, note: note || '' }] }, key);

  // ------------------------------------------------------------- the queue

  function decidedText(b) {
    const waiting = UNDECIDED.reduce((n, k) => n + (b.counts[k] || 0), 0);
    return waiting ? (b.count - waiting) + ' of ' + b.count + ' decided' : 'all ' + b.count + ' decided';
  }

  function drawQueue() {
    const list = $('queue-list');
    const items = state.queue.map((b) =>
      '<li><button type="button" class="qitem" data-batch="' + esc(b.id) + '" aria-current="' + (b.id === state.bid) + '">' +
      '<span class="name">' + esc(b.label || b.id) + '</span>' +
      '<span class="by">' + esc(b.author) + (b.mine ? ' <span class="chip">yours</span>' : '') + '</span>' +
      '<span class="where">' + esc(b.albums.join(', ') || 'No albums found') + '</span>' +
      '<span class="facts"><span class="chip state-' + esc(b.status) + '">' + esc(STATUS[b.status] || b.status) + '</span> ' +
        esc(decidedText(b)) + (b.revision > 1 ? ', round ' + b.revision : '') + '</span>' +
      '</button></li>');
    list.innerHTML = items.join('') || '<li class="hint">Nothing is waiting for review.</li>';
    $('queue-count').textContent = state.queue.length ? plural(state.queue.length, 'batch', 'batches') : '';
  }

  // ------------------------------------------------------------- one batch

  function drawBatch() {
    const box = $('review-batch');
    // With nothing in the queue, the queue itself says so; this side stays
    // empty (and folds away when the two stack on a narrow window).
    box.classList.toggle('empty', !state.bid && !state.queue.length);
    if (!state.bid) {
      box.innerHTML = state.queue.length ? '<p class="hint">Pick a batch from the list to review it.</p>' : '';
      return;
    }
    if (!state.detail) {
      box.innerHTML = '<p class="hint">' + (state.loading ? 'Reading Flickr to check this batch…' : 'This batch couldn’t be opened.') + '</p>';
      return;
    }
    const keep = box.scrollTop;
    const typed = typedValues(box);
    box.innerHTML = headHtml(state.detail) + state.detail.items.map(itemHtml).join('');
    restoreTyped(box, typed);
    box.scrollTop = keep;
    const focus = box.querySelector('[data-autofocus]');
    if (focus) focus.focus();
  }

  // What's typed in an open form survives a redraw (after a refused value,
  // or another decision elsewhere on the page). A field is known by its form
  // ("edit:<key>", "send:<key>", "request") and its part.
  const formFields = (box) => box.querySelectorAll('[data-form] [data-part]');
  const fieldKey = (el) => el.closest('[data-form]').dataset.form + '|' + el.dataset.part;
  function typedValues(box) {
    const out = {};
    formFields(box).forEach((el) => { out[fieldKey(el)] = el.value; });
    return out;
  }
  function restoreTyped(box, typed) {
    formFields(box).forEach((el) => { const k = fieldKey(el); if (k in typed) el.value = typed[k]; });
    box.querySelectorAll('.rb-edit').forEach(syncEditor);
  }

  function headHtml(d) {
    const b = d.batch;
    const waiting = UNDECIDED.reduce((n, k) => n + (b.counts[k] || 0), 0);
    const counts = Object.entries(b.counts).map(([k, n]) => n + ' ' + (STATE_WORDS[k] || k)).join(', ');
    const facts = [
      'by <strong>' + esc(b.author) + '</strong>' + (b.mine ? ' (your own batch: reviewing it is allowed, and the record says who decided)' : ''),
      b.submitted_at ? 'submitted ' + esc(L.ago(Date.parse(b.submitted_at) / 1000)) : '',
      b.revision > 1 ? 'round ' + b.revision : '',
      plural(b.count, 'change') + (counts ? ': ' + esc(counts) : ''),
      d.fetched_at ? 'Flickr read ' + esc(L.ago(d.fetched_at)) : '',
    ].filter(Boolean);
    const err = state.errors.batch ? '<p class="err">' + esc(state.errors.batch) + '</p>' : '';
    const why = b.status === 'withdrawn' ? ' has withdrawn this batch' : ' has reopened this batch to make changes';
    const actions = !b.open ? '<p class="closed">' + esc(b.author) + why + '. It can be reviewed again once it’s resubmitted.</p>'
      : '<div class="rb-actions">' +
        '<button type="button" class="button" data-remaining="accept"' + (waiting ? '' : ' disabled') + '>Accept remaining (' + waiting + ')</button>' +
        '<button type="button" class="button" data-remaining="reject"' + (waiting ? '' : ' disabled') + '>Reject remaining (' + waiting + ')</button>' +
        '<button type="button" class="button" data-request="open" aria-expanded="' + state.requesting + '">Request changes…</button></div>' +
        (state.requesting ? '<div class="rb-form" data-form="request"><label for="request-note">What should ' + esc(b.author) + ' change? The whole batch goes back to them.</label>' +
          '<textarea id="request-note" data-part="note" rows="2" data-autofocus></textarea>' +
          '<p><button type="button" class="button" data-request="send">Send back the batch</button> ' +
          '<button type="button" class="link" data-request="cancel">Cancel</button></p></div>' : '');
    return '<div class="rb-head"><h2>' + esc(b.label || b.id) + ' <span class="chip state-' + esc(b.status) + '">' +
      esc(STATUS[b.status] || b.status) + '</span></h2>' +
      '<p class="rb-facts">' + facts.join(' · ') + '</p>' +
      b.requests.map((r) => '<p class="note"><strong>' + esc(r.by) + '</strong> asked for changes: ' + esc(r.note) + '</p>').join('') +
      actions + err + '</div>';
  }

  function itemHtml(it) {
    const isPhoto = it.target === 'photo';
    const waiting = it.changes.filter((c) => UNDECIDED.includes(c.state)).length;
    const name = it.title || (isPhoto ? (it.date_taken ? L.dateText(it.date_taken) : 'Untitled photo') : 'Untitled album');
    const where = [];
    if (!it.found) where.push('<span class="flag warn">No longer found on Flickr</span>');
    if (isPhoto && it.album) {
      where.push('in ' + esc(it.album.title || 'an untitled album'));
      where.push('<a href="#/label?album=' + encodeURIComponent(it.album.id) + '&photo=' + encodeURIComponent(it.id) + '">Open in Label</a>');
    }
    if (!isPhoto && it.found) where.push('<a href="#/label?album=' + encodeURIComponent(it.id) + '">Open in Label</a>');
    if (it.flickr_url) where.push('<a href="' + esc(it.flickr_url) + '" target="_blank" rel="noopener">Flickr</a>');
    const open = state.detail.batch.open;
    const buttons = open && waiting ? '<div class="rb-item-actions">' +
      '<button type="button" class="button" data-item-remaining="accept" data-target="' + it.target + '" data-id="' + esc(it.id) + '">Accept remaining for this ' + it.target + ' (' + waiting + ')</button>' +
      '<button type="button" class="link" data-item-remaining="reject" data-target="' + it.target + '" data-id="' + esc(it.id) + '">Reject remaining</button></div>' : '';
    const thumb = it.thumb ? (isPhoto && it.large
      ? '<button type="button" class="rb-thumb" data-large="' + esc(it.large) + '" aria-label="Show larger"><img src="' + esc(it.thumb) + '" alt=""></button>'
      : '<span class="rb-thumb"><img src="' + esc(it.thumb) + '" alt=""></span>') : '<span class="rb-thumb empty"></span>';
    return '<section class="rb-item" aria-label="' + esc((isPhoto ? 'Photo: ' : 'Album: ') + name) + '">' +
      '<div class="rb-item-head">' + thumb + '<div class="rb-item-text">' +
        '<h3><span class="kind">' + (isPhoto ? 'Photo' : 'Album') + '</span> ' + esc(name) + '</h3>' +
        '<p class="rb-where">' + where.join(' · ') + '</p>' +
        (it.note ? '<p class="note"><strong>Note from ' + esc(state.detail.batch.author) + ':</strong> ' + esc(it.note) + '</p>' : '') +
      '</div>' + buttons + '</div>' +
      '<table class="rb-changes"><thead><tr><th scope="col">Field</th><th scope="col">On Flickr now</th><th scope="col">They saw</th>' +
        '<th scope="col">Suggested</th><th scope="col">Decision</th></tr></thead><tbody>' +
      it.changes.map(rowHtml).join('') + '</tbody></table></section>';
  }

  // ------------------------------------------------------------- a change

  const isTag = (c) => c.field === 'tags_add' || c.field === 'tags_remove';
  const quiet = (s) => '<span class="quiet">' + esc(s) + '</span>';
  function value(field, v) {
    if (v == null || v === '') return quiet(shown(field, v));
    return '<span class="val">' + esc(shown(field, v)) + '</span>';
  }

  function cells(c) {
    if (isTag(c)) {
      const tag = esc(L.tagLabel(c.tag) === c.tag ? (c.to || c.from) : L.tagLabel(c.tag));
      return [c.field === 'tags_add' ? 'Add tag' : 'Remove tag',
        c.now ? 'has it' : quiet('doesn’t have it'),
        c.from ? 'had it' : quiet('didn’t have it'),
        '<span class="val">' + (c.field === 'tags_add' ? '+ ' : '− ') + tag + '</span>'];
    }
    const label = FIELD_NAMES[c.field] || c.field;
    const same = JSON.stringify(c.now) === JSON.stringify(c.from);
    return [label.charAt(0).toUpperCase() + label.slice(1), value(c.field, c.now),
      same ? quiet('the same') : value(c.field, c.from), value(c.field, c.to)];
  }

  function decisionHtml(c) {
    const open = state.detail.batch.open;
    const word = { pending: 'Waiting', approved: 'Approved', rejected: 'Rejected', sent_back: 'Sent back',
      conflict: 'Conflict', applied: 'Written to Flickr' }[c.state] || c.state;
    const edited = c.state === 'approved' && JSON.stringify(c.value) !== JSON.stringify(c.to);
    const out = ['<span class="chip state-' + esc(c.state) + '">' + esc(edited ? 'Approved, edited' : word) + '</span>'];
    if (c.by && c.state !== 'pending') out.push('<span class="quiet">by ' + esc(c.by) + (c.earlier ? ', in an earlier round' : '') + '</span>');
    if (c.state === 'pending' && c.by) out.push('<span class="quiet">cleared by ' + esc(c.by) + '</span>');
    if (edited) out.push('<span class="edited">→ ' + value(c.field, c.value) + '</span>');
    if (c.note) out.push('<span class="dnote">“' + esc(c.note) + '”</span>');
    if (open && c.state !== 'applied') {
      const b = (d, text, title) => '<button type="button" class="dbtn" data-decide="' + d + '" data-key="' + esc(c.key) + '"' +
        (title ? ' title="' + esc(title) + '"' : '') + (c.state === { approve: 'approved', reject: 'rejected', send_back: 'sent_back' }[d] && !edited ? ' aria-pressed="true"' : '') +
        '>' + text + '</button>';
      out.push('<span class="dbtns">' + b('approve', 'Approve') + (isTag(c) ? '' : b('edit', 'Edit…', 'Approve with a value you change')) +
        b('reject', 'Reject') + b('send_back', 'Send back…', 'Ask the labeler about this change') +
        (c.state !== 'pending' ? b('clear', 'Clear', 'Back to undecided') : '') + '</span>');
    }
    return out.join(' ');
  }

  function rowHtml(c) {
    const [label, now, saw, to] = cells(c);
    const warn = [];
    if (c.flickr_changed) warn.push('<span class="flag warn">Changed on Flickr since they saw it</span>');
    const extra = [];
    c.others.forEach((o) => extra.push('<p class="others">◆ ' + esc(o.author) + ' also suggests ' +
      (isTag(c) ? (c.field === 'tags_add' ? 'adding' : 'removing') + ' it' : '“' + esc(shown(c.field, o.to)) + '”') +
      ' in ' + esc(o.batch) + ' (' + esc((STATUS[o.batch_status] || o.batch_status).toLowerCase()) + ')</p>'));
    if (state.editing === c.key) extra.push(editorHtml(c));
    if (state.sending === c.key) extra.push('<div class="rb-form" data-form="send:' + esc(c.key) + '"><label for="send-note">What should the labeler check?</label>' +
      '<input type="text" id="send-note" data-part="note" data-autofocus placeholder="e.g. Is it Joe or Jo Holmes?">' +
      '<p><button type="button" class="button" data-send="' + esc(c.key) + '">Send back</button> ' +
      '<button type="button" class="link" data-cancel>Cancel</button></p></div>');
    if (state.errors[c.key]) extra.push('<p class="err">' + esc(state.errors[c.key]) + '</p>');
    return '<tr class="state-' + esc(c.state) + '" data-row="' + esc(c.key) + '"><th scope="row">' + esc(label) + '</th>' +
      '<td>' + now + warn.join('') + '</td><td>' + saw + '</td><td>' + to + '</td><td class="decision">' + decisionHtml(c) + '</td></tr>' +
      (extra.length ? '<tr class="sub"><td colspan="5">' + extra.join('') + '</td></tr>' : '');
  }

  // ------------------------------------------------------ editing a value

  const KIND = { title: 'line', item: 'line', description: 'text', date_taken: 'date', credit: 'credit' };
  const kindOf = (f) => KIND[f] || (L.app.config.history[f] ? 'history' : 'line');
  const GRAN = [['', 'Unknown'], ['0', 'Exact day'], ['4', 'Month'], ['6', 'Year'], ['8', 'Circa year']];
  const SHAPE = { 0: 'YYYY-MM-DD', 4: 'YYYY-MM', 6: 'YYYY', 8: 'YYYY' };
  const opts = (pairs, cur) => pairs.map(([v, l]) => '<option value="' + esc(v) + '"' +
    (String(v) === String(cur == null ? '' : cur) ? ' selected' : '') + '>' + esc(l) + '</option>').join('');

  // The editor starts from the reviewer's earlier edit, else the suggestion.
  function editorHtml(c) {
    const v = c.state === 'approved' ? c.value : c.to;
    const kind = kindOf(c.field);
    let control;
    if (kind === 'text') control = '<textarea data-part="text" rows="3" data-autofocus>' + esc(v || '') + '</textarea>';
    else if (kind === 'line') control = '<input type="text" data-part="text" data-autofocus value="' + esc(v || '') + '">';
    else if (kind === 'date') {
      control = '<select data-part="gran" aria-label="Date precision">' + opts(GRAN, v ? v.granularity : '') + '</select>' +
        '<input type="text" data-part="date" data-autofocus aria-label="Date" placeholder="' + (v ? SHAPE[v.granularity] : '') + '" value="' + esc(v ? v.date : '') + '">';
    } else if (kind === 'credit') {
      control = '<select data-part="type" aria-label="Credit type"><option value="">No credit</option>' +
        opts(Object.entries(L.app.config.credit_types), v && v.type) + '</select>' +
        '<input type="text" data-part="name" data-autofocus list="credit-names" aria-label="Credit name" placeholder="Name" value="' + esc(v ? v.name : '') + '">';
    } else {
      const h = L.app.config.history[c.field];
      control = '<select data-part="choice" aria-label="' + esc(h.label) + '"><option value="">Not recorded</option>' +
        opts(Object.entries(h.choices), v && v.choice) + '</select>' +
        '<input type="text" data-part="note" aria-label="' + esc(h.label) + ' (other)" placeholder="What is it?" value="' + esc(v ? v.note : '') + '"' +
        (v && v.choice === 'other' ? '' : ' hidden') + '>';
    }
    return '<div class="rb-form rb-edit" data-edit="' + esc(c.key) + '" data-form="edit:' + esc(c.key) + '"><label>Approve as:</label><div class="row">' + control + '</div>' +
      '<input type="text" data-part="why" placeholder="Note to the labeler (optional)" aria-label="Note to the labeler">' +
      '<p><button type="button" class="button" data-save="' + esc(c.key) + '">Approve this value</button> ' +
      '<button type="button" class="link" data-cancel>Cancel</button></p></div>';
  }

  // The value typed into an editor, or an Error saying what's missing.
  function editedValue(box, field) {
    const part = (n) => box.querySelector('[data-part="' + n + '"]');
    switch (kindOf(field)) {
      case 'text': return part('text').value.trim();
      case 'line': { const t = part('text').value.trim(); return field === 'item' ? (t || null) : t; }
      case 'date': {
        const g = part('gran').value, d = part('date').value.trim();
        if (!g) return null;
        if (!d) return new Error('Type the date as ' + SHAPE[g] + '.');
        return { date: d, granularity: +g };
      }
      case 'credit': {
        const t = part('type').value, n = part('name').value.trim();
        if (!t) return null;
        if (!n) return new Error('Who is it credited to?');
        return { type: t, name: n };
      }
      default: {
        const ch = part('choice').value, note = part('note').value.trim();
        if (!ch) return null;
        if (ch === 'other' && !note) return new Error('Say what “other” is.');
        return { choice: ch, note: ch === 'other' ? note : '' };
      }
    }
  }

  // --------------------------------------------------------- the viewer

  function openLarge(src) {
    $('viewer-img').src = src;
    $('viewer-img').alt = 'Photo';
    $('viewer').hidden = false;
    $('viewer-close').focus();
  }
  function closeLarge() {
    $('viewer').hidden = true;
    $('viewer-img').removeAttribute('src');
  }

  // ------------------------------------------------------------- events

  function findChange(key) {
    for (const it of state.detail.items) for (const c of it.changes) if (c.key === key) return c;
    return null;
  }

  $('queue-list').addEventListener('click', (e) => {
    const b = e.target.closest('[data-batch]');
    if (!b) return;
    L.setParams({ batch: b.dataset.batch });
    openBatch(b.dataset.batch, true);
  });

  $('review-batch').addEventListener('click', (e) => {
    const t = e.target.closest('button');
    if (!t || !state.detail) return;
    const b = state.detail.batch;
    if (t.dataset.large) { openLarge(t.dataset.large); return; }
    if (t.dataset.decide) {
      const key = t.dataset.key, d = t.dataset.decide;
      state.errors[key] = null;
      if (d === 'edit') { state.editing = key; state.sending = null; drawBatch(); return; }
      if (d === 'send_back') { state.sending = key; state.editing = null; drawBatch(); return; }
      state.editing = state.sending = null;
      decide(key, d);
      return;
    }
    if (t.hasAttribute('data-cancel')) { state.editing = state.sending = null; drawBatch(); return; }
    if (t.dataset.save) {
      const key = t.dataset.save, box = t.closest('[data-edit]'), c = findChange(key);
      const v = editedValue(box, c.field);
      if (v instanceof Error) { state.errors[key] = v.message; drawBatch(); return; }
      const why = box.querySelector('[data-part="why"]').value.trim();
      decide(key, 'edit', v, why).then((d) => { if (d) { state.editing = null; drawBatch(); } });
      return;
    }
    if (t.dataset.send) {
      const key = t.dataset.send, note = $('send-note').value.trim();
      if (!note) { state.errors[key] = 'Say what the labeler should check.'; drawBatch(); return; }
      decide(key, 'send_back', null, note).then((d) => { if (d) { state.sending = null; drawBatch(); } });
      return;
    }
    if (t.dataset.itemRemaining) {
      write('/remaining', { action: t.dataset.itemRemaining, target: t.dataset.target, id: t.dataset.id }, 'batch');
      return;
    }
    if (t.dataset.remaining) {
      const n = UNDECIDED.reduce((s, k) => s + (b.counts[k] || 0), 0);
      const verb = t.dataset.remaining === 'accept' ? 'Approve' : 'Reject';
      if (!confirm(verb + ' the ' + plural(n, 'change') + ' still waiting in “' + (b.label || b.id) + '”?\nDecisions already made stay as they are.')) return;
      write('/remaining', { action: t.dataset.remaining }, 'batch');
      return;
    }
    if (t.dataset.request === 'open') { state.requesting = !state.requesting; drawBatch(); return; }
    if (t.dataset.request === 'cancel') { state.requesting = false; drawBatch(); return; }
    if (t.dataset.request === 'send') {
      const note = $('request-note').value.trim();
      if (!note) { state.errors.batch = 'Say what should change.'; drawBatch(); return; }
      write('/request-changes', { note: note }, 'batch').then((d) => { if (d) { state.requesting = false; drawBatch(); } });
    }
  });

  // In an editor: the "other" note shows only for "other", and the date's
  // hint follows its precision. Enter saves a one-line box, Escape cancels.
  function syncEditor(box) {
    const choice = box.querySelector('[data-part="choice"]');
    if (choice) box.querySelector('[data-part="note"]').hidden = choice.value !== 'other';
    const gran = box.querySelector('[data-part="gran"]');
    if (gran) box.querySelector('[data-part="date"]').placeholder = SHAPE[gran.value] || '';
  }
  $('review-batch').addEventListener('change', (e) => {
    const box = e.target.closest('.rb-edit');
    if (!box) return;
    syncEditor(box);
    if (e.target.dataset.part === 'choice' && e.target.value === 'other') box.querySelector('[data-part="note"]').focus();
  });
  $('review-batch').addEventListener('keydown', (e) => {
    const box = e.target.closest('.rb-form');
    if (!box) return;
    if (e.key === 'Escape') { state.editing = state.sending = null; state.requesting = false; drawBatch(); e.preventDefault(); return; }
    if (e.key === 'Enter' && e.target.tagName === 'INPUT') {
      const go = box.querySelector('[data-save], [data-send], [data-request="send"]');
      if (go) { go.click(); e.preventDefault(); }
    }
  });

  document.addEventListener('keydown', (e) => {
    if (!L.isTab('review')) return;
    if (!$('viewer').hidden && e.key === 'Escape') { closeLarge(); e.preventDefault(); }
  });

  // --------------------------------------------------------------- start

  L.view('review', {
    // The Review tab's own link has no batch in it: coming back keeps the
    // batch that was open.
    show(params) {
      loadQueue();
      const bid = params.get('batch') || state.bid;
      if (bid) L.setParams({ batch: bid });
      if (bid !== state.bid || (bid && !state.detail)) openBatch(bid, true);
      else drawBatch();
    },
    reload() {
      return Promise.all([loadQueue(), openBatch(state.bid, true)]);
    },
  });
})(window.Labeler);

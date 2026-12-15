---
    permalink: /about/photos
    title: Photos
    # Photos come live from the club's Flickr account; see _data/photos.yml.
---

Photos from MITOC trips, past and present. Browse the albums, or search by keyword: the search looks at titles, descriptions and tags. Click a tag to narrow things down to photos that have it.

Older photos are also in the [photo gallery (2004–2017)](/legacy-gallery/), and you can search that from the [GNARMPFSK page](/about/gnarmpfsk). Have photos to add, or see one of yourself you'd like taken down? Contact [mitoc-owner@mit.edu](mailto:mitoc-owner@mit.edu).

{% assign cfg = site.data.photos %}
{% capture this_year %}{{ "now" | date: "%Y" }}{% endcapture %}

<style>
  .photo-controls { margin: 20px 0; }
  .photo-controls .form-group { margin-right: 20px; margin-bottom: 10px; vertical-align: top; }
  .photo-search-row { display: flex; flex-wrap: wrap; gap: 8px; max-width: 640px; }
  .photo-search-row input { flex: 1 1 240px; min-width: 0; }
  #photo-advanced-toggle .badge { margin-left: 2px; background: #337ab7; }
  .photo-advanced { margin-top: 12px; padding: 15px 15px 5px; background: #f7f7f7; border: 1px solid #e3e3e3; border-radius: 4px; }
  .photo-advanced .checkbox label { font-weight: normal; }
  /* Bootstrap's .badge and .btn set their own display, which would otherwise
     beat the `hidden` attribute the script uses to show and hide them. */
  .photo-page [hidden] { display: none !important; }
  .photo-status { font-style: italic; }
  .photo-section { margin-bottom: 30px; }
  .photo-section h3 { margin-top: 10px; }
  /* Tags: pills that filter by their tag when clicked. The ones chosen as
     filters are solid, with an x to take them off again. */
  .photo-tags { margin-top: 6px; }
  .photo-tag { display: inline-block; margin: 0 4px 4px 0; padding: 2px 9px; border: 1px solid #c9d8e8; border-radius: 12px;
               background: #f1f6fb; color: #2a5d8a; font-size: 12px; line-height: 18px; white-space: nowrap; }
  button.photo-tag { cursor: pointer; }
  button.photo-tag:hover, button.photo-tag:focus-visible { background: #dfeaf5; }
  .photo-tag-n { margin-left: 3px; color: #7f97ae; }
  .photo-tag-on { background: #337ab7; border-color: #337ab7; color: #fff; }
  .photo-tag-x { margin: 0 -3px 0 5px; padding: 0 2px; border: 0; background: none; color: #fff; font-size: 15px; line-height: 1; }
  .photo-tag-x:hover, .photo-tag-x:focus-visible { color: #ffd; }
  .photo-tag-filter { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; max-width: 640px; }
  .photo-tag-filter .photo-tag { margin: 0; }
  button.photo-tag-on, button.photo-tag-on:hover, button.photo-tag-on:focus-visible { background: #337ab7; border-color: #337ab7; color: #fff; }
  button.photo-tag-on:hover { background: #286090; }
  button.photo-tag-on .photo-tag-n { color: #d6e6f5; }
  /* In Advanced search, the tags take a line of their own above the years. */
  .photo-controls .photo-adv-tags { display: block; margin-right: 0; }
  .photo-adv-tags .photo-tag-filter { margin-top: 2px; max-width: none; }
  /* Results line: the count, and the Albums / Photos switch beside it. */
  .photo-results-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin-bottom: 12px; }
  .photo-results-bar .photo-status { margin: 0; }
  .photo-view-label { margin-right: 4px; color: #777; font-size: 13px; }
  /* Albums: cards with a cover photo, like the GNARMPFSK archive's. */
  .photo-albums { display: flex; flex-wrap: wrap; margin: 0 -15px; }
  .photo-album { margin-bottom: 30px; }
  .photo-album h4 { margin: 8px 0 4px; }
  .photo-album h4 a { color: inherit; }
  .photo-album-cover img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: cover; background: #eee; }
  .photo-meta { color: #777; margin-bottom: 6px; }
  .photo-meta strong { color: #337ab7; font-weight: 600; }
  .photo-album-desc { font-size: 15px; line-height: 1.5; margin: 0; }
  /* Photos: a grid of square-cropped thumbnails; the full photo opens in the lightbox. */
  .photo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 8px; margin-bottom: 15px; }
  .photo-tile { margin: 0; }
  .photo-tile a { display: block; }
  .photo-tile img { display: block; width: 100%; aspect-ratio: 1; object-fit: cover; background: #eee; }
  .photo-tile figcaption { min-height: 1.4em; margin-top: 3px; font-size: 13px; color: #555; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  /* Highlights: one row that scrolls sideways, with arrow buttons at its ends. */
  .photo-strip-wrap { position: relative; }
  .photo-strip { display: flex; gap: 8px; overflow-x: auto; scroll-snap-type: x mandatory; scroll-behavior: smooth;
                 scrollbar-width: none; padding-bottom: 2px; }
  .photo-strip::-webkit-scrollbar { display: none; }
  .photo-strip .photo-tile { flex: 0 0 auto; width: 230px; scroll-snap-align: start; }
  .photo-strip-arrow { position: absolute; top: 115px; z-index: 2; width: 40px; height: 40px; margin-top: -20px; padding: 0;
                       border: 0; border-radius: 20px; background: rgba(255, 255, 255, 0.92); box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
                       color: #333; font-size: 26px; line-height: 38px; }
  .photo-strip-arrow:hover, .photo-strip-arrow:focus-visible { background: #fff; color: #337ab7; }
  .photo-strip-prev { left: -10px; }
  .photo-strip-next { right: -10px; }
  .photo-section h3 a { color: inherit; }
  .photo-year { display: block; color: #888; font-size: 12px; }
  .photo-section h3 small a { color: #337ab7; }
  @media (max-width: 480px) {
    .photo-strip .photo-tile { width: 160px; }
    .photo-strip-arrow { top: 80px; }
    .photo-strip-prev { left: 0; }
    .photo-strip-next { right: 0; }
  }
  .photo-album-head .btn { margin-bottom: 10px; }
  .photo-album-head p { max-width: 760px; margin-bottom: 4px; }
  .photo-album-head .photo-tags { margin-bottom: 12px; }
  @media (max-width: 480px) {
    .photo-grid { grid-template-columns: repeat(auto-fill, minmax(105px, 1fr)); gap: 5px; }
    .photo-tile figcaption { display: none; }
  }
  /* Two-handle year slider, as on the GNARMPFSK page, with a bar per year
     above it counting the photos the other filters would find. */
  .year-hist { display: flex; align-items: flex-end; width: 360px; max-width: 100%; height: 32px; margin-top: 4px; }
  .year-hist span { flex: 1 1 0; min-width: 0; min-height: 1px; background: #cfd8e3; }
  .year-hist span.in-range { background: #337ab7; }
  .year-range { position: relative; width: 360px; max-width: 100%; height: 22px; }
  .year-range-track { position: absolute; left: 0; right: 0; top: 9px; height: 4px; border-radius: 2px; background: #ddd; }
  .year-range-fill { position: absolute; top: 0; bottom: 0; background: #337ab7; border-radius: 2px; }
  .year-range input[type=range] { position: absolute; left: 0; top: 0; width: 100%; height: 22px; margin: 0; background: none; pointer-events: none; -webkit-appearance: none; appearance: none; }
  .year-range input[type=range]::-webkit-slider-runnable-track { background: none; }
  .year-range input[type=range]::-moz-range-track { background: none; }
  .year-range input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; pointer-events: auto; width: 20px; height: 20px; border-radius: 50%; background: #fff; border: 2px solid #337ab7; cursor: pointer; }
  .year-range input[type=range]::-moz-range-thumb { pointer-events: auto; width: 16px; height: 16px; border-radius: 50%; background: #fff; border: 2px solid #337ab7; cursor: pointer; }
  .year-range input[type=range]:focus-visible { outline: none; }
  .year-range input[type=range]:focus-visible::-webkit-slider-thumb { box-shadow: 0 0 0 3px rgba(51, 122, 183, 0.4); }
  .year-range input[type=range]:focus-visible::-moz-range-thumb { box-shadow: 0 0 0 3px rgba(51, 122, 183, 0.4); }
  .year-note { display: block; margin-top: 4px; color: #888; font-size: 12px; font-weight: normal; }
  /* Under the photo and its caption, which move up to make room. */
  #lightbox .lightbox-lucky { bottom: 14px; left: 50%; transform: translateX(-50%); height: 40px; padding: 0 16px; border-radius: 20px; font-size: 15px; white-space: nowrap; }
  #lightbox.lucky-open figure { margin-bottom: 56px; }
  #lightbox.lucky-open img { max-height: calc(100vh - 150px); }
  #lightbox .lightbox-lucky[hidden] { display: none; }
</style>

<div class="photo-page">

<form class="photo-controls" onsubmit="return false">
  <label for="photo-search">Search photos <small class="text-muted">(titles, descriptions and tags)</small></label>
  <div class="photo-search-row">
    <input type="search" id="photo-search" class="form-control" placeholder="Katahdin, Flume, Intervale&hellip;" autocomplete="off">
    <button type="button" class="btn btn-default" id="photo-advanced-toggle" aria-expanded="false" aria-controls="photo-advanced">
      Advanced search <span class="badge" id="photo-advanced-count" hidden></span> <span class="caret"></span>
    </button>
    <button type="button" class="btn btn-default" id="photo-lucky" title="Open a random photo">I'm feeling lucky</button>
  </div>
  {% comment %}Tags chosen as filters, each with an x to remove it; they're chosen in Advanced search.{% endcomment %}
  <div class="photo-tag-filter" id="photo-tags-selected" hidden></div>
  <div class="photo-advanced form-inline" id="photo-advanced" hidden>
    <div class="form-group photo-adv-tags">
      <label id="photo-tags-label">Tags <small class="text-muted">(photos with any of the ones chosen)</small></label>
      <div class="photo-tag-filter" id="photo-tag-chips" role="group" aria-labelledby="photo-tags-label"></div>
    </div>
    <div class="form-group">
      <label id="photo-years-label">Taken: <span id="photo-years-value">{{ cfg.first_year }}–{{ this_year }}</span></label>
      <div class="year-hist" id="photo-year-hist" aria-hidden="true"></div>
      <div class="year-range">
        <div class="year-range-track"><div class="year-range-fill" id="photo-years-fill"></div></div>
        <input type="range" id="photo-year-from" min="{{ cfg.first_year }}" max="{{ this_year }}" step="1" value="{{ cfg.first_year }}" aria-label="Taken from year">
        <input type="range" id="photo-year-to" min="{{ cfg.first_year }}" max="{{ this_year }}" step="1" value="{{ this_year }}" aria-label="Taken to year">
      </div>
      <small class="year-note" id="photo-years-note" hidden>Narrowing the years leaves out photos with no date.</small>
    </div>
    <div class="form-group">
      <label for="photo-sort">Sort photos by</label><br>
      <select id="photo-sort" class="form-control">
        <option value="date-taken-desc">Date taken (newest first)</option>
        <option value="date-taken-asc">Date taken (oldest first)</option>
        <option value="date-posted-desc">Recently added</option>
        <option value="relevance">Best match</option>
      </select>
    </div>
    <div class="form-group">
      <label>Show</label>
      <div class="checkbox"><label><input type="checkbox" id="photo-highlights"> Highlights only</label></div>
    </div>
  </div>
</form>

<div class="photo-album-head" id="photo-album-head" hidden>
  <button type="button" class="btn btn-default btn-sm" id="photo-back">&larr; All albums</button>
  <h3 id="photo-album-title"></h3>
  <p id="photo-album-desc"></p>
  <div class="photo-tags" id="photo-album-tags"></div>
</div>

<div class="photo-results-bar">
  <p id="photo-status" class="text-muted photo-status" hidden></p>
  <div id="photo-view" hidden>
    <span class="photo-view-label" id="photo-view-label">Show matches as</span>
    <div class="btn-group btn-group-xs" role="group" aria-labelledby="photo-view-label">
      <button type="button" class="btn btn-default active" data-view="albums" aria-pressed="true">Albums</button>
      <button type="button" class="btn btn-default" data-view="photos" aria-pressed="false">Photos</button>
    </div>
  </div>
</div>

{% comment %}Shown when nothing is being searched: the highlights, then every album.{% endcomment %}
<div id="photo-browse">
  <div class="photo-section" id="photo-highlights-section" hidden>
    <h3><a href="?highlights=1&amp;view=photos" data-all-highlights>Highlights</a>
      <small><a href="?highlights=1&amp;view=photos" data-all-highlights>View all <span id="photo-highlights-count"></span> &rarr;</a></small></h3>
    <div class="photo-strip-wrap">
      <button type="button" class="photo-strip-arrow photo-strip-prev" id="photo-strip-prev" aria-label="Previous highlights" hidden>&#8249;</button>
      <div class="photo-strip" id="photo-highlights-grid"></div>
      <button type="button" class="photo-strip-arrow photo-strip-next" id="photo-strip-next" aria-label="More highlights" hidden>&#8250;</button>
    </div>
  </div>
  <div class="photo-section">
    <h3>Albums</h3>
    <div class="photo-albums" id="photo-albums"></div>
  </div>
</div>

{% comment %}Albums that have matching photos, when searching by album.{% endcomment %}
<div class="photo-albums" id="photo-album-results" hidden></div>

{% comment %}One album's photos, or the photos matching a search.{% endcomment %}
<div id="photo-results" hidden>
  <div class="photo-grid" id="photo-grid"></div>
  <button type="button" class="btn btn-default" id="photo-more" hidden>Show more photos</button>
</div>

</div>

{% include lightbox.html %}

<script>
(function () {
  var USER = {{ cfg.flickr.user_id | jsonify }};
  var KEY = {{ cfg.flickr.api_key | jsonify }};
  var HIGHLIGHT = {{ cfg.highlights_tag | default: "highlight" | jsonify }};
  var LABELS = {{ cfg.tag_labels | jsonify }} || {};
  var PER_PAGE = 60;
  var CARD_TAGS = 6;
  var SOURCE_LABEL = 'View on Flickr';

  function $(id) { return document.getElementById(id); }
  var search = $('photo-search');
  var status = $('photo-status');
  var browse = $('photo-browse');
  var albumResults = $('photo-album-results');
  var results = $('photo-results');
  var grid = $('photo-grid');
  var more = $('photo-more');
  var albumHead = $('photo-album-head');
  var viewBox = $('photo-view');
  var viewButtons = viewBox.querySelectorAll('[data-view]');
  var selectedBox = $('photo-tags-selected');
  var tagChips = $('photo-tag-chips');
  var yearFrom = $('photo-year-from');
  var yearTo = $('photo-year-to');
  var minYear = +yearFrom.min, maxYear = +yearFrom.max;
  var sortSelect = $('photo-sort');
  var highlightsBox = $('photo-highlights');
  var advancedToggle = $('photo-advanced-toggle');
  var advancedPanel = $('photo-advanced');
  var advancedCount = $('photo-advanced-count');

  // Everything the page shows follows from this, and it is mirrored in the
  // address bar, so a search or an album can be linked to and Back works.
  // Tags are kept in Flickr's form: lowercase, no spaces ("iceclimbing").
  var state = { q: '', tags: [], album: '', view: 'albums', from: minYear, to: maxYear, sort: 'date-taken-desc', highlights: false };
  var request = 0;

  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  // ---- Flickr -----------------------------------------------------------------

  function call(method, params) {
    var q = new URLSearchParams(Object.assign({ method: method, api_key: KEY, format: 'json', nojsoncallback: 1 }, params));
    return fetch('https://api.flickr.com/services/rest/?' + q).then(function (r) { return r.json(); }).then(function (j) {
      if (j.stat !== 'ok') throw new Error(j.message || 'Flickr error');
      return j;
    });
  }

  // Flickr's search cannot say which album a photo is in, so the page keeps
  // its own index: every album's photos with their tags and dates, one
  // request per album, kept for the rest of the visit. Tags, years and
  // album grouping all work from it; only free text goes back to Flickr.
  //   album {id, title, desc, count, cover, page, photos[]}
  //   photo {id, album, title, tags[], year, date, posted, thumb, large, page}
  var INDEX_KEY = 'mitoc-photo-index-v3', INDEX_MAX_AGE = 3600e3;
  var index = null;

  function photoOf(p, albumId) {
    var tags = p.tags ? p.tags.split(' ') : [];
    // Flickr flags a photo whose file carried no date (a scan, say); its
    // date taken is then just the upload day, so the page treats it as undated.
    if (p.title === 'dummy name') p.title = '';   // the placeholder some upload tools leave for an empty title
    var date = p.datetakenunknown === '1' || p.datetakenunknown === 1 ? '' : (p.datetaken || '').slice(0, 10);
    return {
      id: p.id, album: albumId, title: p.title, tags: tags, date: date, year: date ? +date.slice(0, 4) : null,
      posted: +p.dateupload || 0,
      thumb: p.url_w || p.url_z || p.url_c, mid: p.url_z || p.url_c || p.url_w, large: p.url_b || p.url_l || p.url_c || p.url_z || p.url_w,
      page: 'https://www.flickr.com/photos/' + USER + '/' + p.id
    };
  }

  function albumPhotos(id) {
    var out = [];
    function page(n) {
      return call('flickr.photosets.getPhotos', { photoset_id: id, user_id: USER, media: 'photos', per_page: 500, page: n,
                                                   extras: 'tags,date_taken,date_upload,url_w,url_z,url_c,url_b,url_l' })
        .then(function (j) {
          j.photoset.photo.forEach(function (p) { out.push(photoOf(p, id)); });
          return n < +j.photoset.pages ? page(n + 1) : out;
        });
    }
    return page(1);
  }

  function buildIndex() {
    return call('flickr.photosets.getList', { user_id: USER, per_page: 500, primary_photo_extras: 'url_w,url_z' }).then(function (j) {
      var list = j.photosets.photoset.map(function (s) {
        var extra = s.primary_photo_extras || {};
        return { id: s.id, title: s.title._content, desc: s.description._content, count: +s.photos,
                 cover: extra.url_w || extra.url_z, page: 'https://www.flickr.com/photos/' + USER + '/albums/' + s.id, photos: [] };
      });
      // A few albums at a time, so a big account does not fire every request at once.
      var queue = list.slice();
      function worker() {
        var a = queue.shift();
        if (!a) return Promise.resolve();
        return albumPhotos(a.id).then(function (ps) { a.photos = ps; return worker(); });
      }
      return Promise.all([worker(), worker(), worker(), worker()]).then(function () { return list; });
    });
  }

  function loadIndex() {
    if (!index) {
      var cached = null;
      try { cached = JSON.parse(sessionStorage.getItem(INDEX_KEY)); } catch (e) {}
      index = cached && Date.now() - cached.at < INDEX_MAX_AGE ? Promise.resolve(cached.albums) : buildIndex().then(function (albums) {
        try { sessionStorage.setItem(INDEX_KEY, JSON.stringify({ at: Date.now(), albums: albums })); } catch (e) {}
        return albums;
      });
      index.catch(function () { index = null; });
    }
    return index;
  }

  // Free-text search: the ids Flickr matches, in its best-match order.
  var textCache = {};
  function textMatches(q) {
    if (!textCache[q]) {
      var order = {}, n = 0;
      var page = function (p) {
        return call('flickr.photos.search', { user_id: USER, text: q, media: 'photos', per_page: 500, page: p, sort: 'relevance' })
          .then(function (j) {
            j.photos.photo.forEach(function (x) { if (!(x.id in order)) order[x.id] = n++; });
            return p < +j.photos.pages && p < 10 ? page(p + 1) : order;
          });
      };
      textCache[q] = page(1);
      textCache[q].catch(function () { delete textCache[q]; });
    }
    return textCache[q];
  }

  // ---- Tags -------------------------------------------------------------------

  // Flickr stores a tag without its spaces ("ice climbing" becomes iceclimbing).
  function normalizeTag(t) { return String(t).toLowerCase().replace(/[^a-z0-9]/g, ''); }
  function label(t) { return LABELS[t] || t; }
  // Years are searched by the date taken (the slider), not as tags, and the
  // highlight tag has its own row and switch.
  function pillTag(t) { return !/^\d{4}$/.test(t) && t !== normalizeTag(HIGHLIGHT); }

  function countTags(photos) {
    var counts = {};
    photos.forEach(function (p) { p.tags.forEach(function (t) { counts[t] = (counts[t] || 0) + 1; }); });
    return counts;
  }
  function byCount(counts) {
    return function (a, b) { return counts[b] - counts[a] || label(a).localeCompare(label(b)); };
  }

  function tagPills(counts, limit) {
    var list = Object.keys(counts).filter(pillTag).sort(byCount(counts));
    var cut = limit && list.length > limit ? list.slice(0, limit) : list;
    return cut.map(function (t) {
      return '<button type="button" class="photo-tag" data-tag="' + escapeHtml(t) + '" title="Only photos tagged ' + escapeHtml(label(t)) + '">' +
        escapeHtml(label(t)) + '<span class="photo-tag-n">' + counts[t] + '</span></button>';
    }).join('') + (cut.length < list.length ? '<span class="photo-tag-n">+' + (list.length - cut.length) + ' more</span>' : '');
  }

  // The chosen tags, under the search box, and every tag in Advanced search,
  // chosen ones solid. A photo needs only one of the chosen tags, so each
  // count is simply how many photos have that tag.
  var tagPhotos = [];
  function drawSelected(allPhotos) {
    selectedBox.innerHTML = state.tags.map(function (t) {
      return '<span class="photo-tag photo-tag-on">' + escapeHtml(label(t)) +
        '<button type="button" class="photo-tag-x" data-remove-tag="' + escapeHtml(t) + '" aria-label="Remove tag ' + escapeHtml(label(t)) + '">&times;</button></span>';
    }).join('');
    selectedBox.hidden = !state.tags.length;
    if (allPhotos) tagPhotos = allPhotos;
    var counts = countTags(tagPhotos);
    state.tags.forEach(function (t) { counts[t] = counts[t] || 0; });
    tagChips.innerHTML = Object.keys(counts).filter(pillTag).sort(byCount(counts)).map(function (t) {
      var on = state.tags.indexOf(t) >= 0;
      return '<button type="button" class="photo-tag' + (on ? ' photo-tag-on' : '') + '" data-' + (on ? 'remove-tag' : 'chip-tag') + '="' + escapeHtml(t) + '"' +
        ' aria-pressed="' + on + '">' + escapeHtml(label(t)) + '<span class="photo-tag-n">' + counts[t] + '</span></button>';
    }).join('');
  }


  // ---- Matching -----------------------------------------------------------------

  function filtering() { return state.tags.length > 0 || state.highlights || inYears(); }
  function searching() { return !!state.q || filtering(); }
  function inYears() { return state.from > minYear || state.to < maxYear; }

  // Everything that matches the search, before and after the year range:
  // the histogram counts the former, the results show the latter.
  function match(albums, textOrder) {
    // Any one of the chosen tags will do; Highlights only still has to hold too.
    var tags = state.tags, high = state.highlights && normalizeTag(HIGHLIGHT);
    var hist = {}, kept = [];
    albums.forEach(function (a) {
      if (state.album && a.id !== state.album) return;
      a.photos.forEach(function (p) {
        if (textOrder && !(p.id in textOrder)) return;
        if (tags.length && !tags.some(function (t) { return p.tags.indexOf(t) >= 0; })) return;
        if (high && p.tags.indexOf(high) < 0) return;
        if (p.year) hist[p.year] = (hist[p.year] || 0) + 1;
        if (inYears() && (!p.year || p.year < state.from || p.year > state.to)) return;
        kept.push(p);
      });
    });
    return { photos: kept, hist: hist };
  }

  function sortPhotos(photos, textOrder) {
    var seen = {};
    photos = photos.filter(function (p) { return seen[p.id] ? false : (seen[p.id] = true); });
    var byDate = function (a, b) { return !a.date - !b.date || a.date.localeCompare(b.date); };
    if (state.sort === 'date-taken-asc') return photos.sort(byDate);
    if (state.sort === 'date-taken-desc') return photos.sort(function (a, b) { return !a.date - !b.date || b.date.localeCompare(a.date); });
    if (state.sort === 'date-posted-desc') return photos.sort(function (a, b) { return b.posted - a.posted; });
    if (textOrder) return photos.sort(function (a, b) { return textOrder[a.id] - textOrder[b.id]; });
    return photos;
  }

  // ---- Drawing --------------------------------------------------------------------

  // Full screen, a photo links to its album on this page; inside the album
  // there is nowhere further to go, and Flickr is linked from the album's header.
  function tile(p, group) {
    var caption = [p.title, p.year].filter(Boolean).join(' · ');
    var source = group === 'album' ? '' :
      ' data-source="?album=' + encodeURIComponent(p.album) + '" data-source-label="View album"';
    return '<figure class="photo-tile"><a href="' + escapeHtml(p.large) + '" data-lightbox="' + group + '"' +
      ' data-caption="' + escapeHtml(caption) + '"' + source + '>' +
      '<img src="' + escapeHtml(group === 'highlights' ? p.mid || p.thumb : p.thumb) + '" alt="' + escapeHtml(p.title || ('Photo' + (p.year ? ' from ' + p.year : ''))) + '" loading="lazy"></a>' +
      '<figcaption title="' + escapeHtml(caption) + '">' + escapeHtml(p.title) +
      (group === 'highlights' ? '<span class="photo-year">' + (p.year || 'undated') + '</span>' : '') + '</figcaption></figure>';
  }

  // matched: the album's photos that match the current search, or null when browsing.
  function albumCard(a, matched) {
    var desc = a.desc.length > 160 ? a.desc.slice(0, 160).replace(/\s\S*$/, '') + '…' : a.desc;
    var href = '?album=' + encodeURIComponent(a.id);
    var cover = matched ? matched[0].thumb : a.cover;
    var count = matched
      ? '<strong>' + matched.length + ' of ' + a.count + '</strong> photos match'
      : a.count + (a.count === 1 ? ' photo' : ' photos');
    return '<div class="photo-album col-xs-12 col-sm-6 col-md-4">' +
      '<a class="photo-album-cover" href="' + href + '" data-album="' + escapeHtml(a.id) + '">' +
      (cover ? '<img src="' + escapeHtml(cover) + '" alt="" loading="lazy">' : '') + '</a>' +
      '<h4><a href="' + href + '" data-album="' + escapeHtml(a.id) + '">' + escapeHtml(a.title) + '</a></h4>' +
      '<div class="photo-meta">' + count + yearSpan(matched || a.photos) + '</div>' +
      (desc ? '<p class="photo-album-desc">' + escapeHtml(desc) + '</p>' : '') +
      '<div class="photo-tags">' + (a.photos.length ? tagPills(countTags(matched || a.photos), CARD_TAGS) : '') + '</div></div>';
  }

  // "· 1998" or "· 1992–1993", from the photos' dates; "· undated" when none has one.
  function yearSpan(photos) {
    var ys = photos.map(function (p) { return p.year; }).filter(Boolean);
    if (!ys.length) return photos.length ? ' · undated' : '';
    var lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
    return ' · ' + (lo === hi ? lo : lo + '–' + hi);
  }

  var histBars = (function () {
    var box = $('photo-year-hist'), bars = {};
    for (var y = minYear; y <= maxYear; y++) {
      var bar = document.createElement('span');
      bar.style.height = '0';
      box.appendChild(bar);
      bars[y] = bar;
    }
    return bars;
  }());

  function drawHist(counts) {
    var most = 0;
    for (var y in counts) { if (counts[y] > most) most = counts[y]; }
    for (var year = minYear; year <= maxYear; year++) {
      var n = counts[year] || 0, bar = histBars[year];
      bar.style.height = most ? Math.round(n / most * 100) + '%' : '0';
      bar.classList.toggle('in-range', year >= state.from && year <= state.to);
      bar.title = year + ': ' + n + (n === 1 ? ' photo' : ' photos');
    }
  }

  function drawYears() {
    var span = maxYear - minYear || 1;
    var fill = $('photo-years-fill');
    fill.style.left = (state.from - minYear) / span * 100 + '%';
    fill.style.right = (maxYear - state.to) / span * 100 + '%';
    $('photo-years-value').textContent = state.from === state.to ? state.from : state.from + '–' + state.to;
    $('photo-years-note').hidden = !inYears();
    for (var y in histBars) histBars[y].classList.toggle('in-range', +y >= state.from && +y <= state.to);
  }

  function say(text) { status.textContent = text; status.hidden = !text; }
  function failed() { say('Flickr could not be reached just now. Please try again in a moment.'); }
  function plural(n, one, many) { return n.toLocaleString() + ' ' + (n === 1 ? one : many); }

  // Grid of photos, 60 at a time with "Show more".
  var gridPhotos = [], gridShown = 0, gridGroup = '';
  function showGrid(photos, group) {
    gridPhotos = photos; gridShown = 0; gridGroup = group;
    grid.innerHTML = '';
    growGrid();
  }
  function growGrid() {
    var next = gridPhotos.slice(gridShown, gridShown + PER_PAGE);
    grid.insertAdjacentHTML('beforeend', next.map(function (p) { return tile(p, gridGroup); }).join(''));
    gridShown += next.length;
    more.hidden = gridShown >= gridPhotos.length;
  }

  function render() {
    var mine = ++request;
    var changed = state.tags.length + inYears() + (state.sort !== 'date-taken-desc') + state.highlights;
    advancedCount.textContent = changed;
    advancedCount.hidden = !changed;
    Array.prototype.forEach.call(viewButtons, function (b) {
      var on = b.getAttribute('data-view') === state.view;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    drawSelected(null);
    drawYears();

    var mode = state.album ? 'album' : searching() ? 'search' : 'browse';
    browse.hidden = mode !== 'browse';
    albumHead.hidden = mode !== 'album';
    viewBox.hidden = mode !== 'search';
    albumResults.hidden = !(mode === 'search' && state.view === 'albums');
    results.hidden = !(mode === 'album' || (mode === 'search' && state.view === 'photos'));
    if (!index) say(mode === 'search' && state.q ? 'Searching…' : 'Loading photos…');

    Promise.all([loadIndex(), state.q ? textMatches(state.q) : null]).then(function (got) {
      if (mine !== request) return;
      var albums = got[0], textOrder = got[1];
      var all = [];
      albums.forEach(function (a) { all = all.concat(a.photos); });
      drawSelected(state.album ? (albums.filter(function (a) { return a.id === state.album; })[0] || { photos: [] }).photos : all);
      var m = match(albums, textOrder);
      drawHist(m.hist);
      if (mode === 'browse') return showBrowse(albums, all);
      if (mode === 'album') return showAlbum(albums, m);
      return showSearch(albums, m, textOrder);
    }).catch(function () { if (mine === request) failed(); });
  }

  function showBrowse(albums, all) {
    say(albums.length ? '' : 'No albums yet.');
    $('photo-albums').innerHTML = albums.map(function (a) { return albumCard(a, null); }).join('');
    var high = sortPhotos(all.filter(function (p) { return p.tags.indexOf(normalizeTag(HIGHLIGHT)) >= 0; }));
    $('photo-highlights-section').hidden = !high.length;
    $('photo-highlights-grid').innerHTML = high.map(function (p) { return tile(p, 'highlights'); }).join('');
    $('photo-highlights-count').textContent = high.length;
    $('photo-highlights-grid').scrollLeft = 0;
    drawStripArrows();
  }

  function showAlbum(albums, m) {
    var a = albums.filter(function (x) { return x.id === state.album; })[0];
    if (!a) { say('That album could not be found.'); grid.innerHTML = ''; more.hidden = true; return; }
    $('photo-album-title').textContent = a.title;
    $('photo-album-desc').innerHTML = escapeHtml(a.desc) + (a.desc ? ' ' : '') +
      '<a href="' + escapeHtml(a.page) + '" target="_blank" rel="noopener">' + SOURCE_LABEL + '</a>';
    // The album's own tags, counted over the photos still showing.
    $('photo-album-tags').innerHTML = tagPills(countTags(searching() ? m.photos : a.photos));
    // Album order unless asked otherwise, so a trip still reads in sequence.
    var photos = state.sort === 'date-taken-desc' && !state.q ? m.photos : sortPhotos(m.photos);
    say(searching()
      ? (m.photos.length ? plural(m.photos.length, 'photo', 'photos') + ' of ' + a.photos.length + ' match' + (m.photos.length === 1 ? 'es.' : '.') : 'No photos in this album match.')
      : plural(a.photos.length, 'photo', 'photos'));
    showGrid(photos, 'album');
  }

  function showSearch(albums, m, textOrder) {
    if (state.view === 'photos') {
      var photos = sortPhotos(m.photos, textOrder);
      say(photos.length ? plural(photos.length, 'photo matches', 'photos match') + '.' : 'No photos match.');
      return showGrid(photos, state.highlights ? 'highlights' : 'search');
    }
    var groups = {};
    m.photos.forEach(function (p) { (groups[p.album] = groups[p.album] || []).push(p); });
    var hits = albums.filter(function (a) { return groups[a.id]; });
    var photoCount = m.photos.length;
    say(hits.length ? plural(photoCount, 'photo', 'photos') + ' in ' + plural(hits.length, 'album', 'albums') + ' match.' : 'No photos match.');
    albumResults.innerHTML = hits.map(function (a) { return albumCard(a, groups[a.id]); }).join('');
  }

  // ---- The address bar ------------------------------------------------------------

  function readUrl() {
    var u = new URLSearchParams(location.search);
    state.q = u.get('q') || '';
    state.tags = (u.get('tags') || '').split(',').map(normalizeTag).filter(Boolean);
    state.album = u.get('album') || '';
    state.view = u.get('view') === 'photos' ? 'photos' : 'albums';
    state.from = Math.max(minYear, +u.get('from') || minYear);
    state.to = Math.min(maxYear, +u.get('to') || maxYear);
    state.sort = u.get('sort') || 'date-taken-desc';
    state.highlights = u.get('highlights') === '1';
    readUrlInputs();
  }

  // Put the controls back in step with the state.
  function readUrlInputs() {
    search.value = state.q;
    yearFrom.value = state.from; yearTo.value = state.to;
    sortSelect.value = state.sort;
    highlightsBox.checked = state.highlights;
  }

  function writeUrl(push) {
    var u = new URLSearchParams();
    if (state.album) u.set('album', state.album);
    if (state.q) u.set('q', state.q);
    if (state.tags.length) u.set('tags', state.tags.join(','));
    if (state.view !== 'albums') u.set('view', state.view);
    if (state.from > minYear) u.set('from', state.from);
    if (state.to < maxYear) u.set('to', state.to);
    if (state.sort !== 'date-taken-desc') u.set('sort', state.sort);
    if (state.highlights) u.set('highlights', '1');
    var url = location.pathname + (u.toString() ? '?' + u.toString().replace(/%2C/g, ',') : '');
    history[push ? 'pushState' : 'replaceState'](null, '', url);
  }

  function update(push) { writeUrl(push); render(); }
  function toTop() { window.scrollTo(0, document.querySelector('.photo-controls').offsetTop); }

  // ---- Controls -------------------------------------------------------------------

  // A tag narrows whatever is showing: inside an album it filters that
  // album, anywhere else it searches every album.
  function addTag(t) {
    t = normalizeTag(t);
    if (!t || state.tags.indexOf(t) >= 0) return;
    state.tags.push(t);
    update(true);
  }

  var typing = null;
  search.addEventListener('input', function () {
    clearTimeout(typing);
    typing = setTimeout(function () { state.q = search.value.trim(); update(false); }, 350);
  });
  Array.prototype.forEach.call(viewButtons, function (b) {
    b.addEventListener('click', function () { state.view = b.getAttribute('data-view'); update(false); });
  });
  // Keep the handles from crossing; the one being dragged stops at the other.
  var sliding = null;
  function slid() {
    state.from = +yearFrom.value; state.to = +yearTo.value;
    drawYears();
    clearTimeout(sliding);
    sliding = setTimeout(function () { update(false); }, 200);
  }
  yearFrom.addEventListener('input', function () { if (+yearFrom.value > +yearTo.value) yearFrom.value = yearTo.value; slid(); });
  yearTo.addEventListener('input', function () { if (+yearTo.value < +yearFrom.value) yearTo.value = yearFrom.value; slid(); });
  yearFrom.addEventListener('pointerdown', function () { yearFrom.style.zIndex = 2; yearTo.style.zIndex = 1; });
  yearTo.addEventListener('pointerdown', function () { yearTo.style.zIndex = 2; yearFrom.style.zIndex = 1; });
  sortSelect.addEventListener('change', function () { state.sort = sortSelect.value; update(false); });
  highlightsBox.addEventListener('change', function () { state.highlights = highlightsBox.checked; update(false); });
  advancedToggle.addEventListener('click', function () {
    var open = advancedPanel.hidden;
    advancedPanel.hidden = !open;
    advancedToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    advancedToggle.classList.toggle('active', open);
  });
  more.addEventListener('click', growGrid);

  // The highlights strip scrolls by about a screenful per arrow press; each
  // arrow shows only while there is more in its direction.
  var strip = $('photo-highlights-grid');
  function drawStripArrows() {
    var room = strip.scrollWidth - strip.clientWidth;
    $('photo-strip-prev').hidden = strip.scrollLeft <= 4;
    $('photo-strip-next').hidden = strip.scrollLeft >= room - 4;
  }
  function scrollStrip(dir) { strip.scrollBy({ left: dir * Math.max(strip.clientWidth - 230, 230), behavior: 'smooth' }); }
  $('photo-strip-prev').addEventListener('click', function () { scrollStrip(-1); });
  $('photo-strip-next').addEventListener('click', function () { scrollStrip(1); });
  strip.addEventListener('scroll', drawStripArrows, { passive: true });
  window.addEventListener('resize', drawStripArrows);

  // Which album the photo open full screen belongs to, read from the viewer's
  // "View album" link as it changes (opening a photo, or arrowing to the next).
  var lightboxAlbum = '';
  new MutationObserver(function () {
    var src = document.querySelector('#lightbox .lightbox-source');
    var m = src && /album=([^&]+)/.exec(src.getAttribute('href') || '');
    lightboxAlbum = m ? decodeURIComponent(m[1]) : '';
  }).observe(document.querySelector('#lightbox .lightbox-source'), { attributes: true, attributeFilter: ['href'] });

  // I'm feeling lucky: a random photo from the index, opened full screen
  // right where the visitor is, with "View album" under it to go see the rest.
  // A copy of the button sits in the viewer's corner while a lucky photo is
  // up, so the next one is a click away; it goes when the viewer closes.
  var luckyBox = document.createElement('div');
  luckyBox.hidden = true;
  document.body.appendChild(luckyBox);
  var lightbox = $('lightbox');
  var luckyAgain = document.createElement('button');
  luckyAgain.type = 'button';
  luckyAgain.className = 'lightbox-lucky';
  luckyAgain.textContent = "I'm feeling lucky";
  luckyAgain.title = 'Show another random photo';
  luckyAgain.hidden = true;
  lightbox.appendChild(luckyAgain);
  function setLucky(on) {
    luckyAgain.hidden = !on;
    lightbox.classList.toggle('lucky-open', on);
  }
  new MutationObserver(function () {
    if (lightbox.hidden) setLucky(false);
  }).observe(lightbox, { attributes: true, attributeFilter: ['hidden'] });
  function feelLucky() {
    loadIndex().then(function (albums) {
      var all = [];
      albums.forEach(function (a) { all = all.concat(a.photos); });
      if (!all.length) return;
      var p = all[Math.floor(Math.random() * all.length)];
      // A one-photo group for the viewer, built from the same tile as the grids.
      luckyBox.innerHTML = tile(p, 'lucky');
      luckyBox.querySelector('a').click();
      setLucky(true);
    });
  }
  $('photo-lucky').addEventListener('click', feelLucky);
  luckyAgain.addEventListener('click', feelLucky);

  document.addEventListener('click', function (e) {
    // "View album" under a full-screen photo. The viewer's own history entry
    // becomes the album's, so Back from the album returns to where the photo
    // was opened, and the viewer then closes without going back itself.
    var toAlbum = e.target.closest('.lightbox-source');
    if (toAlbum && lightboxAlbum && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      state = { q: '', tags: [], album: lightboxAlbum, view: state.view, from: minYear, to: maxYear, sort: 'date-taken-desc', highlights: false };
      readUrlInputs();
      writeUrl(false);
      document.querySelector('#lightbox .lightbox-close').click();
      render();
      toTop();
      return;
    }
    // "Highlights" (or "View all"): every highlight as a scrolling grid.
    var allHigh = e.target.closest('[data-all-highlights]');
    if (allHigh && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      state = { q: '', tags: [], album: '', view: 'photos', from: minYear, to: maxYear, sort: 'date-taken-desc', highlights: true };
      readUrlInputs();
      update(true);
      toTop();
      return;
    }
    // A tag in Advanced search adds to the chosen ones, right where it is.
    var chip = e.target.closest('[data-chip-tag]');
    if (chip) {
      addTag(chip.getAttribute('data-chip-tag'));
      return;
    }
    var pill = e.target.closest('[data-tag]');
    if (pill) {
      // A pill on an album card (in a list of albums) opens the search;
      // one under an open album's title stays inside that album.
      addTag(pill.getAttribute('data-tag'));
      toTop();
      return;
    }
    var x = e.target.closest('[data-remove-tag]');
    if (x) {
      var t = x.getAttribute('data-remove-tag');
      state.tags = state.tags.filter(function (s) { return s !== t; });
      update(false);
      return;
    }
    // Album links are real links (so they open in a new tab too), handled
    // here for an ordinary click. The search carries into the album, so
    // opening a match shows the photos that matched.
    var link = e.target.closest('[data-album]');
    if (!link || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    state.album = link.getAttribute('data-album');
    update(true);
    toTop();
  });
  $('photo-back').addEventListener('click', function () {
    state.album = '';
    update(true);
  });
  window.addEventListener('popstate', function () { readUrl(); render(); });

  readUrl();
  render();
})();
</script>

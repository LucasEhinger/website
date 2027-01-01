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
  .photo-tag-filter { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; max-width: 640px; }
  .photo-tag-filter .photo-tag { margin: 0; }
  button.photo-tag-on, button.photo-tag-on:hover, button.photo-tag-on:focus-visible { background: #337ab7; border-color: #337ab7; color: #fff; }
  button.photo-tag-on:hover { background: #286090; }
  button.photo-tag-on .photo-tag-n { color: #d6e6f5; }
  /* Tags, under the search box: click one to narrow to it, click it again to undo. */
  /* A row per tag group (_data/photos.yml), its name on the left. */
  .photo-tag-row { margin-top: 10px; }
  .photo-tag-group { display: flex; align-items: baseline; gap: 10px; margin-bottom: 6px; }
  .photo-tag-group-name { flex: none; width: 62px; font-size: 13px; font-weight: 700; }
  .photo-tag-row .photo-tag-filter { margin-top: 0; max-width: none; }
  .photo-tag-row .photo-tag-note { display: block; color: #888; font-size: 12px; }
  /* No photo has this tag along with the tags chosen in the other rows. */
  .photo-tag.photo-tag-zero { opacity: 0.5; }
  /* Results line: the count, and the Albums / Photos switch beside it. */
  .photo-results-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin-bottom: 12px; }
  .photo-results-bar .photo-status { margin: 0; }
  .photo-view-label { margin-right: 4px; color: #777; font-size: 13px; }
  /* Albums: compact cards (cover, title, count and years) in a grid, two
     across on a phone. The description and tags are in the album itself. */
  .photo-albums { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 20px 16px; margin-bottom: 10px; }
  .photo-album { min-width: 0; }
  .photo-album h4 { margin: 7px 0 2px; font-size: 15px; line-height: 1.35;
                    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .photo-album h4 a { color: inherit; }
  .photo-album-cover img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: cover; background: #eee; border-radius: 3px; }
  .photo-meta { color: #777; font-size: 13px; }
  .photo-meta strong { color: #337ab7; font-weight: 600; }
  @media (max-width: 480px) {
    .photo-albums { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px 10px; }
  }
  /* Albums by decade, newest first, with a row of decades to jump to. */
  .photo-jump { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 18px; }
  .photo-jump .photo-tag { margin: 0; font-size: 13px; }
  .photo-decade { margin-bottom: 26px; scroll-margin-top: 66px; }   /* clear of the fixed 50px navbar */
  .photo-decade-head { margin: 0 0 12px; padding-bottom: 6px; border-bottom: 1px solid #e5e5e5; font-size: 19px; }
  .photo-decade-head small { margin-left: 6px; color: #777; font-size: 13px; font-weight: normal; }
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
  .photo-copy-link { padding: 0; border: 0; background: none; color: #337ab7; }
  .photo-copy-link:hover, .photo-copy-link:focus { color: #23527c; text-decoration: underline; }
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
  @media (min-width: 900px) {
    #lightbox.has-info.info-open .lightbox-lucky { left: calc(50% - 170px); }
  }
  @media (max-width: 899px) {
    #lightbox.has-info.info-open .lightbox-lucky { display: none; }
  }
  /* The details panel beside a full-screen photo (filled by detailsHtml below). */
  #lightbox .lbi-title { margin: 0 0 4px; color: #fff; font-size: 20px; line-height: 1.3; }
  #lightbox .lbi-date { margin: 0 0 14px; color: #bbb; }
  #lightbox .lbi-unknown { font-style: italic; color: #999; }
  #lightbox .lbi-desc { margin: 0 0 14px; white-space: pre-line; overflow-wrap: anywhere; }
  #lightbox .lbi-facts { margin: 0 0 14px; }
  #lightbox .lbi-facts dt { color: #999; font-size: 12px; font-weight: normal; text-transform: uppercase; letter-spacing: 0.04em; }
  #lightbox .lbi-facts dd { margin: 0 0 10px; }
  #lightbox .lightbox-info a { color: #9cc8f0; }
  #lightbox .lbi-tags { display: flex; flex-wrap: wrap; gap: 6px; }
  #lightbox .lbi-tags a { padding: 1px 10px; border: 1px solid #4a6076; border-radius: 12px; color: #cfe0f0; font-size: 13px; text-decoration: none; }
  #lightbox .lbi-tags a:hover, #lightbox .lbi-tags a:focus-visible { background: #2c3e50; }
  #lightbox .lbi-actions { margin: 18px 0 0; padding-top: 14px; border-top: 1px solid #333; }
  #lightbox .lbi-actions a { display: block; margin-bottom: 6px; }
  /* The viewer styles its own buttons as round overlay controls; these are
     plain text buttons in the panel. */
  #lightbox .lightbox-info .lbi-share { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 8px; }
  #lightbox .lightbox-info .lbi-share button { position: static; padding: 4px 12px; border: 1px solid #4a6076; border-radius: 4px;
                                               background: none; color: #cfe0f0; font-size: 14px; line-height: 1.4; }
  #lightbox .lightbox-info .lbi-share button:hover, #lightbox .lightbox-info .lbi-share button:focus-visible { background: #2c3e50; }
</style>

<div class="photo-page">

<form class="photo-controls" onsubmit="return false">
  <label for="photo-search">Search photos <small class="text-muted">(titles, descriptions, tags and albums)</small></label>
  <div class="photo-search-row">
    <input type="search" id="photo-search" class="form-control" placeholder="Katahdin, Flume, Intervale&hellip;" autocomplete="off">
    <button type="button" class="btn btn-default" id="photo-advanced-toggle" aria-expanded="false" aria-controls="photo-advanced">
      Advanced search <span class="badge" id="photo-advanced-count" hidden></span> <span class="caret"></span>
    </button>
    <button type="button" class="btn btn-default" id="photo-lucky" title="Open a random photo">I'm feeling lucky</button>
  </div>
  {% comment %}Every tag, with how many photos have it; chosen ones are solid. Filled in once the photos load.{% endcomment %}
  <div class="photo-tag-row" id="photo-tag-row" hidden>
    <div id="photo-tag-chips"></div>
    <span class="photo-tag-note" id="photo-tag-note" hidden>Any chosen tag in a row will do; with tags chosen in more than one row, photos need one from each. Click a tag again to remove it.</span>
  </div>
  <div class="photo-advanced form-inline" id="photo-advanced" hidden>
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
    {% comment %}By decade, newest first: a button per decade, then a section per decade.{% endcomment %}
    <nav class="photo-jump" id="photo-albums-jump" aria-label="Jump to a decade" hidden></nav>
    <div id="photo-albums"></div>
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
  var tagRow = $('photo-tag-row');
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

  // Everything shown here is as Flickr has it now, in a few requests a visit
  // (Flickr allows a key about 3,600 an hour, for all visitors together):
  //   - every photo's title, description, tags and dates, 500 a request;
  //   - the album list, 500 a request, with each album's last-changed time.
  // Which photos are in an album takes a request per album, so that comes
  // from the copy saved when the site was last built (search/photos.json, see
  // _plugins/flickr_photos_index.rb), or from this browser's own notes, and
  // only albums changed since are asked about.
  // Without the saved copy the page still works, with more requests; without
  // Flickr, it shows the saved copy.
  //   album {id, title, desc, count, cover, page, updated, photos[], pending, loose}
  //     pending: which photos are in it is not known yet (see MAX_ALBUMS)
  //     loose:   not a Flickr album, but the photos that are in none
  //   photo {id, album, title, desc, tags[], year, date, gran, posted, thumb, mid, large, original, ow, oh, page}
  var PHOTOS_URL = '{{ "/search/photos.json" | relative_url }}';
  var FRESH_FOR = 15 * 60e3;   // how long Flickr's answers are reused in this browser
  var MAX_PAGES = 10;          // with a saved copy to fall back on, only the newest 5,000 photos are checked live
  var MAX_ALBUMS = 30;         // changed albums asked about per visit; the rest when opened, or next visit
  var LOOSE = 'unsorted';
  var index = null;    // a promise of the albums
  var loaded = null;   // the albums, once they are in
  var photosById = {};

  function getJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ': ' + r.status);
      return r.json();
    });
  }

  // This browser's copy of Flickr's answers, shared by its tabs. Storage can
  // be full or off; the page then just asks Flickr.
  function recall(key) {
    try { return JSON.parse(localStorage.getItem('mitoc-photos-1-' + key)); } catch (e) { return null; }
  }
  function remember(key, data) {
    try { localStorage.setItem('mitoc-photos-1-' + key, JSON.stringify(data)); } catch (e) {}
  }
  // Flickr's answer if it is recent, or else a new one; an old one is better
  // than none when Flickr is out of reach.
  function fresh(key, ask) {
    var old = recall(key);
    if (old && Date.now() - old.at < FRESH_FOR) return Promise.resolve(old.data);
    return ask().then(function (data) { remember(key, { at: Date.now(), data: data }); return data; },
                      function () { return old ? old.data : null; });
  }

  // A photo as the saved copy has it (photo_of in the plugin makes the same):
  // short names, and each image's server, secret and sizes rather than links.
  function compact(p) {
    // Flickr flags a photo whose file carried no date (a scan, say); its
    // date taken is then just the upload day, so the page treats it as undated.
    var unknown = +p.datetakenunknown === 1;
    var out = {
      id: p.id, t: p.title === 'dummy name' ? '' : p.title,   // the placeholder some upload tools leave for an empty title
      d: (p.description && p.description._content) || '', g: p.tags || '',
      dt: unknown ? '' : (p.datetaken || '').slice(0, 10), up: +p.dateupload || 0, s: p.server, k: p.secret,
      z: (p.url_w ? 'w' : '') + (p.url_z ? 'z' : '') + (p.url_c ? 'c' : '') + (p.url_l ? 'b' : '')
    };
    // How exact the date is: 0 to the second, 4 the month, 6 the year, 8 circa.
    if (+p.datetakengranularity && !unknown) out.gr = +p.datetakengranularity;
    if (p.url_o) { out.o = p.url_o; out.ow = +p.width_o || 0; out.oh = +p.height_o || 0; }
    return out;
  }

  // Sizes: w 400px, z 640, c 800, b 1024. A photo too small for any of them
  // has only its original.
  function imageUrl(p, prefer) {
    for (var i = 0; i < prefer.length; i++) {
      if (p.z.indexOf(prefer[i]) >= 0) return 'https://live.staticflickr.com/' + p.s + '/' + p.id + '_' + p.k + '_' + prefer[i] + '.jpg';
    }
    return p.o || 'https://live.staticflickr.com/' + p.s + '/' + p.id + '_' + p.k + '.jpg';
  }
  function photoOf(p, albumId) {
    return {
      id: p.id, album: albumId, title: p.t, desc: p.d, tags: p.g ? p.g.split(' ') : [],
      date: p.dt, year: p.dt ? +p.dt.slice(0, 4) : null, gran: p.gr || 0, posted: p.up,
      thumb: imageUrl(p, 'wzc'), mid: imageUrl(p, 'zcw'), large: imageUrl(p, 'bczw'),
      original: p.o || '', ow: p.ow || 0, oh: p.oh || 0,
      page: 'https://www.flickr.com/photos/' + USER + '/' + p.id
    };
  }

  // The club's public photos, newest upload first: {photos, all}. `all` is
  // false when only the newest were fetched, the saved copy having the rest.
  // That stops only once it is past everything uploaded since the copy was
  // made, so a big upload shows in full.
  function livePhotos(saved) {
    return fresh('photos', function () {
      var out = [];
      function page(n) {
        return call('flickr.people.getPhotos', { user_id: USER, per_page: 500, page: n,
                                                 extras: 'media,description,tags,date_taken,date_upload,url_w,url_z,url_c,url_l,url_o' })
          .then(function (j) {
            out[n - 1] = j.photos.photo.filter(function (p) { return p.media !== 'video'; }).map(compact);
            return +j.photos.pages;
          });
      }
      function done(all) { return { photos: [].concat.apply([], out), all: all }; }
      // Four at a time.
      function from(n, pages, site) {
        if (n > pages) return done(true);
        var last = out[n - 2], oldest = last && last.length ? last[last.length - 1].up : Infinity;
        if (site && n > MAX_PAGES && oldest < site.at) return done(false);
        var batch = [];
        for (var i = n; i < n + 4 && i <= pages; i++) batch.push(page(i));
        return Promise.all(batch).then(function () { return from(n + 4, pages, site); });
      }
      return page(1).then(function (pages) { return saved.then(function (site) { return from(2, pages, site); }); });
    });
  }

  function liveAlbums() {
    return fresh('albums', function () {
      var out = [];
      function page(n) {
        return call('flickr.photosets.getList', { user_id: USER, per_page: 500, page: n }).then(function (j) {
          out = out.concat(j.photosets.photoset.map(function (s) {
            return { id: s.id, title: s.title._content, desc: s.description._content, count: +s.photos, updated: String(s.date_update), primary: s.primary };
          }));
          return n < +j.photosets.pages ? page(n + 1) : out;
        });
      }
      return page(1);
    });
  }

  // Which photos an album holds, in its order. Kept in this browser until the
  // album changes, however long that is.
  var members = recall('members') || {};
  function askMembers(a) {
    var ids = [];
    function page(n) {
      return call('flickr.photosets.getPhotos', { photoset_id: a.id, user_id: USER, media: 'photos', per_page: 500, page: n }).then(function (j) {
        ids = ids.concat(j.photoset.photo.map(function (p) { return p.id; }));
        return n < +j.photoset.pages ? page(n + 1) : ids;
      });
    }
    return page(1).then(function () { members[a.id] = { updated: a.updated, count: a.count, ids: ids }; return ids; });
  }

  function fill(a, ids) {
    a.photos = ids.filter(function (id) { return photosById[id]; }).map(function (id) { return photoOf(photosById[id], a.id); });
  }

  function buildIndex() {
    var saved = getJson(PHOTOS_URL).catch(function () { return null; });
    return Promise.all([saved, livePhotos(saved), liveAlbums()]).then(function (got) {
      var site = got[0], live = got[1], list = got[2] || (site && site.albums);
      if (!list || !(live || site)) throw new Error('No saved photos, and Flickr could not be reached');

      // Flickr's photos, and the saved copy's for any older than those fetched.
      // A newer one that Flickr no longer lists was deleted or made private.
      photosById = {};
      var oldest = live && live.photos.length ? live.photos[live.photos.length - 1].up : Infinity;
      if (site && !(live && live.all)) site.photos.forEach(function (p) { if (!live || p.up <= oldest) photosById[p.id] = p; });
      if (live) live.photos.forEach(function (p) { photosById[p.id] = p; });

      var known = {};
      if (site) site.albums.forEach(function (a) { known[a.id] = a; });
      var changed = [], kept = {};
      var albums = list.map(function (s) {
        var a = { id: s.id, title: s.title, desc: s.desc, count: s.count, updated: s.updated, primary: s.primary,
                  page: 'https://www.flickr.com/photos/' + USER + '/albums/' + s.id, photos: [] };
        var same = [known[s.id], members[s.id]].filter(function (m) { return m && m.updated === s.updated && m.count === s.count; })[0];
        if (same) a.ids = same.ids;
        else changed.push(a);
        if (same && same === members[s.id]) kept[s.id] = same;   // the saved copy's need no note of their own
        return a;
      });
      members = kept;

      // The latest changed first, a few at a time. One that fails, or is past
      // the limit, makes do with what was known of it, or else its cover.
      changed.sort(function (a, b) { return b.updated - a.updated; });
      var queue = changed.slice(0, MAX_ALBUMS);
      function worker() {
        var a = queue.shift();
        if (!a) return Promise.resolve();
        return askMembers(a).then(function (ids) { a.ids = ids; }, function () {}).then(worker);
      }
      return Promise.all([worker(), worker(), worker(), worker()]).then(function () {
        remember('members', members);
        var placed = {};
        albums.forEach(function (a) {
          if (!a.ids) { a.pending = true; a.ids = known[a.id] ? known[a.id].ids : [a.primary]; }
          fill(a, a.ids);
          a.ids.forEach(function (id) { placed[id] = true; });
          var cover = photosById[a.primary];
          a.cover = cover ? imageUrl(cover, 'wzc') : a.photos.length ? a.photos[0].thumb : '';
        });
        var loose = Object.keys(photosById).filter(function (id) { return !placed[id]; })
          .sort(function (x, y) { return photosById[y].up - photosById[x].up; });
        if (loose.length) {
          var some = albums.some(function (a) { return a.pending; });
          var box = { id: LOOSE, title: 'Unsorted photos', count: loose.length, loose: true,
                      desc: some ? 'Photos that are not in an album, or whose album has not loaded yet.' : 'Photos that are not in an album yet.',
                      page: 'https://www.flickr.com/photos/' + USER + '/' };
          fill(box, loose);
          box.cover = box.photos[0].thumb;
          albums.push(box);
        }
        return albums;
      });
    });
  }

  // Opening an album whose photos were not asked about yet.
  function loadPending(a) {
    return askMembers(a).then(function (ids) {
      a.pending = false;
      fill(a, ids);
      remember('members', members);
      var mine = {};
      ids.forEach(function (id) { mine[id] = true; });
      loaded.forEach(function (box) {
        if (box.loose) { box.photos = box.photos.filter(function (p) { return !mine[p.id]; }); box.count = box.photos.length; }
      });
      loaded = loaded.filter(function (box) { return !box.loose || box.count; });
      index = Promise.resolve(loaded);
      lookup.albums = null;
      textCache = {};
    });
  }

  function loadIndex() {
    if (!index) {
      index = buildIndex();
      index.then(function (albums) { loaded = albums; }, function () { index = null; });
    }
    return index;
  }

  // A photo or album by its id, from the albums that are in.
  var lookup = { albums: null, photos: {}, byAlbum: {} };
  function findPhoto(id) { indexLookup(); return lookup.photos[id]; }
  function findAlbum(id) { indexLookup(); return lookup.byAlbum[id]; }
  function indexLookup() {
    if (!loaded || lookup.albums === loaded) return;
    lookup = { albums: loaded, photos: {}, byAlbum: {} };
    loaded.forEach(function (a) {
      lookup.byAlbum[a.id] = a;
      a.photos.forEach(function (p) { if (!lookup.photos[p.id]) lookup.photos[p.id] = p; });
    });
  }

  // Free-text search, here in the browser: every word typed has to begin a
  // word in a photo's title, tags, album title or description. Best match
  // ranks a word found in the title over the tags, the album, then the description.
  function searchWords(s) {
    return String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(/[^a-z0-9]+/).filter(Boolean);
  }
  function has(field, w) { return field.indexOf(' ' + w) >= 0; }
  var textCache = {};
  function textMatches(albums, q) {
    var qs = searchWords(q);
    if (!qs.length) return null;
    var key = qs.join(' ');
    if (textCache[key]) return textCache[key];
    var scores = {}, dates = {};
    albums.forEach(function (a) {
      var album = a.loose ? '' : ' ' + searchWords(a.title).join(' ');
      a.photos.forEach(function (p) {
        if (!p.hay) {
          p.hay = { t: ' ' + searchWords(p.title).join(' '), d: ' ' + searchWords(p.desc).join(' '),
                    g: ' ' + p.tags.map(function (t) { return t + ' ' + searchWords(label(t)).join(' '); }).join(' ') };
        }
        var score = 0;
        for (var i = 0; i < qs.length; i++) {
          var w = qs[i];
          var s = has(p.hay.t, w) ? 8 : has(p.hay.g, w) ? 4 : has(album, w) ? 2 : has(p.hay.d, w) ? 1 : 0;
          if (!s) return;
          score += s;
        }
        if (!(p.id in scores) || score > scores[p.id]) scores[p.id] = score;
        dates[p.id] = p.date;
      });
    });
    var order = {};
    Object.keys(scores).sort(function (x, y) { return scores[y] - scores[x] || (dates[y] || '').localeCompare(dates[x] || ''); })
      .forEach(function (id, n) { order[id] = n; });
    return (textCache[key] = order);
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

  // Tag groups (Activity, Place…) from _data/photos.yml; any other tag is in "More".
  var GROUPS = ({{ cfg.tag_groups | jsonify }} || []).map(function (g) {
    return { name: String(g.name), tags: (g.tags || []).map(normalizeTag) };
  });
  var GROUP_OF = {};
  GROUPS.forEach(function (g) { g.tags.forEach(function (t) { if (!GROUP_OF[t]) GROUP_OF[t] = g.name; }); });
  var MORE = 'More';
  function groupOf(t) { return GROUP_OF[t] || MORE; }

  // Whether a photo has the chosen tags: one of them from each group that
  // has any chosen. `except` leaves one group out (for counting its own tags).
  function hasChosenTags(p, except) {
    var need = {};
    state.tags.forEach(function (t) {
      var g = groupOf(t);
      if (g !== except) (need[g] = need[g] || []).push(t);
    });
    return Object.keys(need).every(function (g) {
      return need[g].some(function (t) { return p.tags.indexOf(t) >= 0; });
    });
  }

  // Every tag under the search box, a row per group, chosen ones solid (click
  // again to take one off). Inside an album, only its own tags. Each count is
  // how many photos have that tag and also the tags chosen in the other rows,
  // so a 0 in another row means adding that tag would find nothing.
  var tagPhotos = [];
  function drawTags(allPhotos) {
    if (allPhotos) tagPhotos = allPhotos;
    tagRow.hidden = !tagPhotos.length;   // until the photos are in, every count would read 0
    $('photo-tag-note').hidden = !state.tags.length;
    var present = countTags(tagPhotos);
    var grouped = {};
    GROUPS.forEach(function (g) { g.tags.forEach(function (t) { grouped[t] = true; }); });
    var rows = GROUPS.map(function (g) { return { name: g.name, tags: g.tags }; });
    rows.push({ name: MORE, tags: Object.keys(present).filter(function (t) { return !grouped[t]; }).sort(byCount(present)) });
    tagChips.innerHTML = rows.map(function (row, i) {
      var shown = row.tags.filter(function (t) { return pillTag(t) && (present[t] || state.tags.indexOf(t) >= 0); });
      if (!shown.length) return '';
      var counts = countTags(tagPhotos.filter(function (p) { return hasChosenTags(p, row.name); }));
      return '<div class="photo-tag-group"><span class="photo-tag-group-name" id="photo-tag-group-' + i + '">' + escapeHtml(row.name) + '</span>' +
        '<div class="photo-tag-filter" role="group" aria-labelledby="photo-tag-group-' + i + '">' + shown.map(function (t) {
          var on = state.tags.indexOf(t) >= 0, n = counts[t] || 0;
          return '<button type="button" class="photo-tag' + (on ? ' photo-tag-on' : n ? '' : ' photo-tag-zero') + '"' +
            ' data-' + (on ? 'remove-tag' : 'chip-tag') + '="' + escapeHtml(t) + '" aria-pressed="' + on + '">' +
            escapeHtml(label(t)) + '<span class="photo-tag-n">' + n + '</span></button>';
        }).join('') + '</div></div>';
    }).join('');
  }


  // ---- Matching -----------------------------------------------------------------

  function filtering() { return state.tags.length > 0 || state.highlights || inYears(); }
  function searching() { return !!state.q || filtering(); }
  function inYears() { return state.from > minYear || state.to < maxYear; }

  // Everything that matches the search, before and after the year range:
  // the histogram counts the former, the results show the latter.
  function match(albums, textOrder) {
    // One chosen tag from each tag group in use (hasChosenTags); Highlights
    // only still has to hold too.
    var tags = state.tags, high = state.highlights && normalizeTag(HIGHLIGHT);
    var hist = {}, kept = [];
    albums.forEach(function (a) {
      if (state.album && a.id !== state.album) return;
      a.photos.forEach(function (p) {
        if (textOrder && !(p.id in textOrder)) return;
        if (tags.length && !hasChosenTags(p)) return;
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

  // A photo's date, only as exact as Flickr says it is: "October 10, 2026",
  // "March 1993", "2001", "circa 1993". Short form: just the year ("c. 1993").
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  function dateLabel(p, short) {
    if (!p.date) return '';
    var y = p.date.slice(0, 4), month = MONTHS[+p.date.slice(5, 7) - 1];
    if (p.gran >= 8) return (short ? 'c. ' : 'circa ') + y;
    if (p.gran >= 6 || short || !month) return y;
    if (p.gran >= 4) return month + ' ' + y;
    return month + ' ' + +p.date.slice(8, 10) + ', ' + y;
  }

  // Each tile opens full screen; the details panel there (detailsHtml) finds
  // the photo again by its data-photo-id.
  function tile(p, group) {
    var when = dateLabel(p, true);
    var caption = [p.title, when].filter(Boolean).join(' · ');
    return '<figure class="photo-tile"><a href="' + escapeHtml(p.large) + '" data-lightbox="' + group + '"' +
      ' data-photo-id="' + escapeHtml(p.id) + '" data-caption="' + escapeHtml(caption) + '">' +
      '<img src="' + escapeHtml(group === 'highlights' ? p.mid || p.thumb : p.thumb) + '" alt="' + escapeHtml(p.title || ('Photo' + (when ? ' from ' + when : ''))) + '" loading="lazy"></a>' +
      '<figcaption title="' + escapeHtml(caption) + '">' + escapeHtml(p.title) +
      (group === 'highlights' ? '<span class="photo-year">' + (when || 'undated') + '</span>' : '') + '</figcaption></figure>';
  }

  // A compact card: cover, title, count and years. The description and tags
  // are shown once the album is open.
  // matched: the album's photos that match the current search, or null when browsing.
  function albumCard(a, matched) {
    var href = '?album=' + encodeURIComponent(a.id);
    var cover = matched ? matched[0].thumb : a.cover;
    var count = matched
      ? '<strong>' + matched.length + ' of ' + a.count + '</strong> match'
      : a.count + (a.count === 1 ? ' photo' : ' photos');
    return '<div class="photo-album">' +
      '<a class="photo-album-cover" href="' + href + '" data-album="' + escapeHtml(a.id) + '" tabindex="-1" aria-hidden="true">' +
      (cover ? '<img src="' + escapeHtml(cover) + '" alt="" loading="lazy">' : '') + '</a>' +
      '<h4 title="' + escapeHtml(a.title) + '"><a href="' + href + '" data-album="' + escapeHtml(a.id) + '">' + escapeHtml(a.title) + '</a></h4>' +
      '<div class="photo-meta">' + count + yearSpan(matched || a.photos) + '</div></div>';
  }

  // An album's first and last year, from its photos' dates (null when none is dated).
  function albumYears(a) {
    var ys = a.photos.map(function (p) { return p.year; }).filter(Boolean);
    return ys.length ? { lo: Math.min.apply(null, ys), hi: Math.max.apply(null, ys) } : null;
  }
  // Newest trip first, by its photos' dates, not by when the album was made
  // on Flickr; undated albums last.
  function newestFirst(albums) {
    var years = {};
    albums.forEach(function (a) { years[a.id] = albumYears(a); });
    return albums.slice().sort(function (a, b) {
      if (a.loose || b.loose) return !!a.loose - !!b.loose;
      var ya = years[a.id], yb = years[b.id];
      if (!ya || !yb) return !ya - !yb || a.title.localeCompare(b.title);
      return yb.hi - ya.hi || yb.lo - ya.lo || a.title.localeCompare(b.title);
    });
  }

  // Browsing: a section per decade (by each album's latest year), newest
  // first, and a button per decade to jump to it. Photos in no album are last.
  function drawDecades(albums) {
    var sections = [], byKey = {};
    newestFirst(albums).forEach(function (a) {
      var y = albumYears(a);
      var key = a.loose ? 'Unsorted' : y ? Math.floor(y.hi / 10) * 10 + 's' : 'Undated';
      if (!byKey[key]) { byKey[key] = { key: key, albums: [] }; sections.push(byKey[key]); }
      byKey[key].albums.push(a);
    });
    var jump = $('photo-albums-jump');
    jump.innerHTML = sections.map(function (s) {
      return '<button type="button" class="photo-tag" data-jump="' + s.key + '">' + s.key +
        '<span class="photo-tag-n">' + (s.albums[0].loose ? s.albums[0].count : s.albums.length) + '</span></button>';
    }).join('');
    jump.hidden = sections.length < 2;
    $('photo-albums').innerHTML = sections.map(function (s) {
      return '<section class="photo-decade" id="albums-' + s.key + '">' +
        '<h4 class="photo-decade-head">' + s.key + ' <small>' + (s.albums[0].loose ? 'not in an album yet' : plural(s.albums.length, 'album', 'albums')) + '</small></h4>' +
        '<div class="photo-albums">' + s.albums.map(function (a) { return albumCard(a, null); }).join('') + '</div></section>';
    }).join('');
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
    var changed = inYears() + (state.sort !== 'date-taken-desc') + state.highlights;   // what is set in Advanced search
    advancedCount.textContent = changed;
    advancedCount.hidden = !changed;
    Array.prototype.forEach.call(viewButtons, function (b) {
      var on = b.getAttribute('data-view') === state.view;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    drawTags(null);
    drawYears();

    var mode = state.album ? 'album' : searching() ? 'search' : 'browse';
    browse.hidden = mode !== 'browse';
    albumHead.hidden = mode !== 'album';
    viewBox.hidden = mode !== 'search';
    albumResults.hidden = !(mode === 'search' && state.view === 'albums');
    results.hidden = !(mode === 'album' || (mode === 'search' && state.view === 'photos'));
    if (!index) say(mode === 'search' && state.q ? 'Searching…' : 'Loading photos…');

    loadIndex().then(function (albums) {
      if (mine !== request) return;
      var open = state.album && findAlbum(state.album);
      if (open && open.pending) {
        say('Loading photos…');
        return loadPending(open).then(function () { if (mine === request) render(); });
      }
      // A photo link without its album, or whose photo has since moved to
      // another (out of "Unsorted", say): find the album it is in now.
      var linked = pendingPhoto && findPhoto(pendingPhoto);
      if (linked && !(open && open.photos.some(function (p) { return p.id === linked.id; }))) {
        state.album = linked.album;
        return render();
      }
      var textOrder = state.q ? textMatches(albums, state.q) : null;
      var all = [];
      albums.forEach(function (a) { all = all.concat(a.photos); });
      drawTags(state.album ? (albums.filter(function (a) { return a.id === state.album; })[0] || { photos: [] }).photos : all);
      var m = match(albums, textOrder);
      drawHist(m.hist);
      if (!state.album) pendingPhoto = '';
      if (mode === 'browse') return showBrowse(albums, all);
      if (mode === 'album') return showAlbum(albums, m);
      return showSearch(albums, m, textOrder);
    }).catch(function () { if (mine === request) failed(); });
  }

  function showBrowse(albums, all) {
    say(albums.length ? '' : 'No albums yet.');
    drawDecades(albums);
    var high = sortPhotos(all.filter(function (p) { return p.tags.indexOf(normalizeTag(HIGHLIGHT)) >= 0; }));
    $('photo-highlights-section').hidden = !high.length;
    $('photo-highlights-grid').innerHTML = high.map(function (p) { return tile(p, 'highlights'); }).join('');
    $('photo-highlights-count').textContent = high.length;
    $('photo-highlights-grid').scrollLeft = 0;
    drawStripArrows();
  }

  function showAlbum(albums, m) {
    var a = albums.filter(function (x) { return x.id === state.album; })[0];
    if (!a) { pendingPhoto = ''; say('That album could not be found.'); grid.innerHTML = ''; more.hidden = true; return; }
    $('photo-album-title').textContent = a.title;
    $('photo-album-desc').innerHTML = escapeHtml(a.desc) + (a.desc ? ' ' : '') +
      '<a href="' + escapeHtml(a.page) + '" target="_blank" rel="noopener">' + SOURCE_LABEL + '</a>' +
      ' &middot; <button type="button" class="photo-copy-link" data-copy-link="' + escapeHtml(location.origin + albumPath(a.id)) + '">Copy link</button>';
    // The album's own tags, counted over the photos still showing.
    $('photo-album-tags').innerHTML = tagPills(countTags(searching() ? m.photos : a.photos));
    // Album order unless asked otherwise, so a trip still reads in sequence.
    var photos = state.sort === 'date-taken-desc' && !state.q ? m.photos : sortPhotos(m.photos);
    say(searching()
      ? (m.photos.length ? plural(m.photos.length, 'photo', 'photos') + ' of ' + a.photos.length + ' match' + (m.photos.length === 1 ? 'es.' : '.') : 'No photos in this album match.')
      : plural(a.photos.length, 'photo', 'photos'));
    showGrid(photos, 'album');
    openPendingPhoto();
  }

  function showSearch(albums, m, textOrder) {
    if (state.view === 'photos') {
      var photos = sortPhotos(m.photos, textOrder);
      say(photos.length ? plural(photos.length, 'photo matches', 'photos match') + '.' : 'No photos match.');
      return showGrid(photos, state.highlights ? 'highlights' : 'search');
    }
    var groups = {};
    m.photos.forEach(function (p) { (groups[p.album] = groups[p.album] || []).push(p); });
    var hits = newestFirst(albums.filter(function (a) { return groups[a.id]; }));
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
    pendingPhoto = u.get('photo') || '';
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

  // ---- The full-screen viewer's details panel ---------------------------------

  var lightbox = $('lightbox');

  // Flickr descriptions may hold a little HTML; the panel shows them as text.
  // (Never write the page body's closing tag in this script, even in a
  // string: the jekyll-target-blank plugin cuts the page at the first one.)
  function plainText(html) {
    var doc = new DOMParser().parseFromString(String(html || '').replace(/<br\s*\/?>/gi, '\n'), 'text/html');
    return (doc.body ? doc.body.textContent : '').trim();
  }
  // Credits, as the club writes them: a description that ends with
  // "Photo: Jane Doe." or "Provided by Joe Holmes." Failing that, an album
  // description that says so anywhere ("Provided by Joe Holmes. Ice climbing…").
  var PHOTO_CREDIT = /(?:^|\s)(Photos?:|Photos? by|Provided by)\s*([^\n]{1,80}?)\.?\s*$/i;
  var ALBUM_CREDIT = /(Photos?:|Photos? by|Provided by)\s*([^.\n]{1,80})/i;
  function creditOf(m) { return { label: /^provided/i.test(m[1]) ? 'Provided by' : 'Photo by', name: m[2].trim() }; }
  function words(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, ''); }

  function detailsHtml(p) {
    var album = findAlbum(p.album);
    var desc = plainText(p.desc), who = null;
    var m = PHOTO_CREDIT.exec(desc);
    if (m) { who = creditOf(m); desc = desc.slice(0, m.index).trim(); }
    if (!who && album) { m = ALBUM_CREDIT.exec(plainText(album.desc)); if (m) who = creditOf(m); }
    // Many descriptions only repeat the title ("Yurt construction." under
    // "Yurt construction (2)"); those add nothing.
    if (desc && p.title && words(p.title).indexOf(words(desc)) >= 0) desc = '';
    var when = dateLabel(p, false);
    var tags = p.tags.filter(pillTag);
    return '<h2 class="lbi-title">' + (p.title ? escapeHtml(p.title) : '<span class="lbi-unknown">Untitled</span>') + '</h2>' +
      '<p class="lbi-date">' + (when ? escapeHtml(when) : '<span class="lbi-unknown">Date unknown</span>') + '</p>' +
      (desc ? '<p class="lbi-desc">' + escapeHtml(desc) + '</p>' : '') +
      '<dl class="lbi-facts">' +
        (album ? '<dt>Album</dt><dd><a href="?album=' + encodeURIComponent(album.id) + '" data-viewer-album="' + escapeHtml(album.id) + '">' +
                 escapeHtml(album.title) + '</a></dd>' : '') +
        (who ? '<dt>' + who.label + '</dt><dd>' + escapeHtml(who.name) + '</dd>' : '') +
        (tags.length ? '<dt>Tags</dt><dd class="lbi-tags">' + tags.map(function (t) {
          return '<a href="?tags=' + encodeURIComponent(t) + '&amp;view=photos" data-viewer-tag="' + escapeHtml(t) + '" title="All photos tagged ' +
            escapeHtml(label(t)) + '">' + escapeHtml(label(t)) + '</a>';
        }).join('') + '</dd>' : '') +
      '</dl>' +
      '<div class="lbi-actions"><a href="' + escapeHtml(p.page) + '" target="_blank" rel="noopener">' + SOURCE_LABEL + ' &#8599;</a>' +
        (p.original ? '<a href="' + escapeHtml(p.original) + '" target="_blank" rel="noopener">Full size' +
                      (p.ow && p.oh ? ' (' + p.ow + ' &times; ' + p.oh + ')' : '') + ' &#8599;</a>' : '') +
        '<div class="lbi-share">' +
          '<button type="button" data-copy-link="' + escapeHtml(photoLink(p, album)) + '">Copy link</button>' +
          (navigator.share ? '<button type="button" data-share-link="' + escapeHtml(photoLink(p, album)) + '" data-share-title="' +
                             escapeHtml(p.title || (album && album.title) || 'MITOC photo') + '">Share&hellip;</button>' : '') +
        '</div></div>';
  }

  // Links to this page: an album (?album=) or one photo in it (&photo=).
  // A photo's link always names an album, wherever it was opened, so it
  // opens with that album behind it.
  function albumPath(albumId) { return location.pathname + '?album=' + encodeURIComponent(albumId); }
  function photoPath(p, album) { return albumPath(album ? album.id : p.album) + '&photo=' + encodeURIComponent(p.id); }
  function photoLink(p, album) { return location.origin + photoPath(p, album); }

  // "Copy link": to the clipboard, saying so on the button for a moment.
  // Where the browser will not allow that, the link is shown to copy by hand.
  function copyLink(button) {
    var url = button.getAttribute('data-copy-link');
    var done = function () {
      button.textContent = 'Link copied';
      setTimeout(function () { button.textContent = 'Copy link'; }, 2000);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(url).then(done, function () { window.prompt('Copy this link:', url); });
    } else {
      window.prompt('Copy this link:', url);
    }
  }

  // The photo showing in the viewer, preferring the open album's copy of
  // one that is in more than one album.
  function viewerPhoto(id) {
    var open = state.album && findAlbum(state.album);
    var here = open && open.photos.filter(function (p) { return p.id === id; })[0];
    return here || findPhoto(id);
  }

  lightbox.addEventListener('lightbox:show', function (e) {
    var id = e.detail.item.getAttribute('data-photo-id');
    var p = id && viewerPhoto(id);
    if (!p) return;
    e.detail.setInfo(detailsHtml(p));
    // The address bar names the photo while it is up, so it can be copied
    // from there too. Only the viewer's own history entry is rewritten, so
    // closing it goes back to the address from before.
    if (history.state && history.state.lightbox) history.replaceState(history.state, '', photoPath(p));
  });

  // A link to one photo (&photo= in the address) opens its album, then the
  // photo full screen. The address beneath the viewer drops the photo, so
  // closing it leaves the album showing.
  var pendingPhoto = '';
  function openPendingPhoto() {
    var id = pendingPhoto;
    pendingPhoto = '';
    if (!id) return;
    if (!(history.state && history.state.lightbox)) writeUrl(false);
    var find = function () { return grid.querySelector('[data-photo-id="' + CSS.escape(id) + '"]'); };
    while (!find() && gridShown < gridPhotos.length) growGrid();
    var link = find();
    if (!link) { say('That photo could not be found.'); return; }
    link.scrollIntoView({ block: 'center' });
    link.click();
  }

  // An album or tag link in the panel leads elsewhere on this page. The
  // viewer's own history entry becomes the new view's, so Back returns to
  // where the photo was opened, and the viewer then closes without going
  // back itself.
  function leaveViewer(next) {
    state = Object.assign({ q: '', tags: [], album: '', view: state.view, from: minYear, to: maxYear, sort: 'date-taken-desc', highlights: false }, next);
    readUrlInputs();
    writeUrl(false);
    lightbox.querySelector('.lightbox-close').click();
    render();
    toTop();
  }

  // I'm feeling lucky: a random photo from the index, opened full screen
  // right where the visitor is, with its details and album beside it.
  // A copy of the button sits in the viewer while a lucky photo is up, so
  // the next one is a click away; it goes when the viewer closes.
  var luckyBox = document.createElement('div');
  luckyBox.hidden = true;
  document.body.appendChild(luckyBox);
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
  lightbox.addEventListener('lightbox:close', function () { setLucky(false); });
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
    // Copying or sharing a link to a photo (details panel) or an album (its header).
    var copy = e.target.closest('[data-copy-link]');
    if (copy) { copyLink(copy); return; }
    var share = e.target.closest('[data-share-link]');
    if (share) {
      navigator.share({ title: share.getAttribute('data-share-title'), url: share.getAttribute('data-share-link') }).catch(function () {});
      return;
    }
    // A decade above the albums: scroll down to its section.
    var jumpTo = e.target.closest('[data-jump]');
    if (jumpTo) {
      var section = $('albums-' + jumpTo.getAttribute('data-jump'));
      if (section) section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    // An album or tag in the full-screen viewer's details panel.
    var fromViewer = e.target.closest('[data-viewer-album], [data-viewer-tag]');
    if (fromViewer && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      var toAlbum = fromViewer.getAttribute('data-viewer-album');
      leaveViewer(toAlbum ? { album: toAlbum } : { tags: [fromViewer.getAttribute('data-viewer-tag')], view: 'photos' });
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

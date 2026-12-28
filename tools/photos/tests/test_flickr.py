import pytest

from labeling import fields as F
from labeling.flickr import FlickrError, Reader, album_from_flickr, load_site, photo_from_flickr

USER = "123@N01"
SITE = {
    "api_key": "k", "user_id": USER, "highlights_tag": "highlight", "tag_labels": {},
    "tag_groups": [{"name": "Activity", "tags": ["hiking"]}, {"name": "Place", "tags": ["camelot", "intervale"]}],
}
PLACES = {"camelot", "intervale"}


def flickr_set(id="9", title="Camelot", desc="Camelot, March 1993.", photos=2):
    return {"id": id, "title": {"_content": title}, "description": {"_content": desc}, "photos": photos,
            "date_update": "1700000000", "primary_photo_extras": {"url_q": f"https://img/{id}_q.jpg"}}


def flickr_photo(id="1", **kw):
    p = {"id": id, "title": "Roof work", "description": {"_content": "Framing the roof.\n\nPhoto: Joe Holmes."},
         "tags": "camelot hiking", "machine_tags": "", "datetaken": "1993-03-01 00:00:00",
         "datetakengranularity": "4", "datetakenunknown": "0", "lastupdate": "1700000001",
         "url_q": f"https://img/{id}_q.jpg", "url_z": f"https://img/{id}_z.jpg"}
    p.update(kw)
    return p


ALBUM = album_from_flickr(flickr_set(), USER)


# ----------------------------------------------------------------- conversion

def test_album_conversion():
    assert ALBUM["title"] == "Camelot" and ALBUM["missing"] == []
    a = album_from_flickr(flickr_set(title="Unlabeled", desc="Provided by Joe Holmes. Ice climbing at Flume."), USER)
    assert a["missing"] == ["title"]
    assert a["description"] == "Ice climbing at Flume."
    assert a["credit"] == {"type": "provided", "name": "Joe Holmes"}
    assert album_from_flickr(flickr_set(desc=""), USER)["missing"] == ["description"]


def test_a_complete_photo():
    p = photo_from_flickr(flickr_photo(), ALBUM, USER, PLACES)
    assert p["title"] == "Roof work"
    assert p["description"] == "Framing the roof."
    assert p["credit"] == {"type": "photo", "name": "Joe Holmes"}
    assert p["date_taken"] == {"date": "1993-03", "granularity": 4}
    assert p["tags"] == ["camelot", "hiking"]
    assert p["missing"] == ["history"]
    assert p["large"] == "https://img/1_z.jpg"            # no url_b: falls back to the medium size
    assert p["flickr_url"] == f"https://www.flickr.com/photos/{USER}/1"


def test_a_bare_photo_is_missing_everything():
    p = photo_from_flickr(flickr_photo(title="dummy name", description={"_content": ""}, tags="",
                                       datetakenunknown="1"), ALBUM, USER, PLACES)
    assert p["title"] == ""
    assert p["missing"] == ["title", "date", "description", "credit", "place", "history"]


def test_weak_values_count_as_missing():
    p = photo_from_flickr(flickr_photo(title="Camelot", description={"_content": "Camelot."}), ALBUM, USER, PLACES)
    assert "title" in p["missing"]          # just the album's title
    assert "description" in p["missing"]    # just repeats the title


def test_album_credit_covers_its_photos():
    album = album_from_flickr(flickr_set(desc="Provided by Joe Holmes."), USER)
    p = photo_from_flickr(flickr_photo(description={"_content": "Roof."}), album, USER, PLACES)
    assert p["credit"] is None
    assert p["credit_from_album"] == {"type": "provided", "name": "Joe Holmes"}
    assert "credit" not in p["missing"]


def test_html_in_descriptions():
    p = photo_from_flickr(flickr_photo(description={"_content": "Inside &quot;the whale&quot;.<br>Provided by Joe Holmes."}),
                          ALBUM, USER, PLACES)
    assert p["description"] == 'Inside "the whale".'
    assert p["credit"] == {"type": "provided", "name": "Joe Holmes"}


def test_machine_tags_are_history_not_tags():
    p = photo_from_flickr(flickr_photo(tags="camelot mitoc:digitized=slidescan mitoc:acquired=found",
                                       machine_tags="mitoc:digitized=slidescan mitoc:acquired=found"),
                          ALBUM, USER, PLACES)
    assert p["tags"] == ["camelot"]
    assert p["history"] == {"digitized": {"choice": "slidescan", "note": ""}, "acquired": {"choice": "found", "note": ""}}
    assert "history" not in p["missing"]


# --------------------------------------------------------------------- reader

class FakeFlickr:
    """Answers the few calls the reader makes, and counts them."""
    def __init__(self, sets, photos, info=None):
        self.sets, self.photos, self.info, self.calls = sets, photos, info or {}, []

    def __call__(self, params):
        self.calls.append(params["method"])
        m = params["method"]
        if m == "flickr.photosets.getList":
            return {"stat": "ok", "photosets": {"photoset": self.sets}}
        if m == "flickr.photosets.getPhotos":
            return {"stat": "ok", "photoset": {"photo": self.photos[params["photoset_id"]], "pages": 1}}
        if m == "flickr.photos.getInfo":
            raws = self.info[params["photo_id"]]
            return {"stat": "ok", "photo": {"tags": {"tag": [{"raw": r, "machine_tag": 1} for r in raws]}}}
        return {"stat": "fail", "message": "Unknown method"}


@pytest.fixture
def clock():
    class Clock:
        t = 1000.0
        def __call__(self): return self.t
    return Clock()


def test_reader_counts_and_caches(tmp_path, clock):
    fake = FakeFlickr([flickr_set("9"), flickr_set("8", title="Unlabeled")],
                      {"9": [flickr_photo("1"), flickr_photo("2", title="", tags="")], "8": [flickr_photo("3")]})
    r = Reader(SITE, tmp_path, fetch=fake, clock=clock)
    albums = r.albums()
    assert [(a["id"], a["need_info"]) for a in albums] == [("9", 1), ("8", 0)]   # photo 2 has no title
    assert albums[0]["missing_counts"]["place"] == 1
    assert (albums[0]["first_year"], albums[0]["last_year"]) == (1993, 1993)
    assert len(fake.calls) == 3

    r.albums()
    r.album("9")
    assert len(fake.calls) == 3                       # all from the cache
    clock.t += 3601
    r.albums()
    assert len(fake.calls) == 6                       # an hour later, read again
    r.album("9", refresh=True)
    assert len(fake.calls) == 7
    with pytest.raises(LookupError):
        r.album("nope")


def test_reader_fetches_typed_history_only_when_needed(tmp_path, clock):
    squashed = "mitoc:item=slidebox3sleeve14 mitoc:digitized=slidescan"
    fake = FakeFlickr([flickr_set("9")],
                      {"9": [flickr_photo("1", machine_tags=squashed), flickr_photo("2", machine_tags="mitoc:digitized=flatbed")]},
                      info={"1": ['mitoc:item="Slide box 3, sleeve 14"', "mitoc:digitized=slidescan"]})
    r = Reader(SITE, tmp_path, fetch=fake, clock=clock)
    photos = r.album("9")["photos"]
    assert photos[0]["history"]["item"] == "Slide box 3, sleeve 14"
    assert photos[1]["history"] == {"digitized": {"choice": "flatbed", "note": ""}}
    assert fake.calls.count("flickr.photos.getInfo") == 1
    clock.t += 99999
    r.album("9", refresh=True)
    assert fake.calls.count("flickr.photos.getInfo") == 1   # photo unchanged: info kept


def test_flickr_errors(tmp_path):
    r = Reader(SITE, tmp_path, fetch=lambda p: {"stat": "fail", "message": "Invalid API Key"})
    with pytest.raises(FlickrError, match="Invalid API Key"):
        r.albums()


def test_the_sites_settings_load():
    site = load_site()
    assert site["user_id"] and site["api_key"]
    assert any(g["name"] == "Place" for g in site["tag_groups"])


def test_history_choices_survive_flickrs_squashing():
    # Flickr's listings lowercase machine tags and drop their spaces; the
    # choice keys must come through that unchanged.
    for h in F.HISTORY.values():
        for key in h["choices"]:
            assert key == F.normalize_tag(key)

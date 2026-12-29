import pytest

from labeler import create_app
from labeling.flickr import Reader
from labeling.store import Store
from test_flickr import SITE, FakeFlickr, flickr_photo, flickr_set

PEOPLE = {"ann": {"name": "Ann", "roles": ["label", "review"]}}


@pytest.fixture
def client(tmp_path):
    fake = FakeFlickr([flickr_set("9")], {"9": [flickr_photo("1")]})
    reader = Reader(SITE, tmp_path / "cache", fetch=fake)
    store = Store(tmp_path / "labels", PEOPLE, "ann")
    return create_app(reader, store).test_client()


def test_page_and_session(client):
    assert b"MITOC photo labeling" in client.get("/").data
    assert client.get("/static/common.js").status_code == 200
    assert client.get("/static/label.js").status_code == 200
    assert client.get("/static/review.js").status_code == 200
    assert client.get("/static/review.css").status_code == 200
    assert client.get("/static/tags.js").status_code == 200
    assert client.get("/static/tags.css").status_code == 200
    assert client.get("/api/session").json == {"me": "ann", "name": "Ann", "roles": ["label", "review"]}


def test_config(client):
    c = client.get("/api/config").json
    assert c["hidden_tags"] == ["highlight"]
    assert "digitized" in c["history"]
    assert c["counted"] == ["title", "date", "description", "place"]


def test_albums_and_photos(client):
    albums = client.get("/api/albums").json["albums"]
    assert [a["id"] for a in albums] == ["9"]
    data = client.get("/api/albums/9").json
    assert data["album"]["title"] == "Camelot"
    assert data["photos"][0]["id"] == "1"
    assert client.get("/api/albums/404").status_code == 404


def test_flickr_failure_is_reported(tmp_path):
    reader = Reader(SITE, tmp_path, fetch=lambda p: {"stat": "fail", "message": "Service unavailable"})
    app = create_app(reader, Store(tmp_path / "labels", PEOPLE, "ann"))
    r = app.test_client().get("/api/albums")
    assert r.status_code == 502 and "Service unavailable" in r.json["error"]

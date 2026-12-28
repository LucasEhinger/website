"""The labeling routes: edits become changes in the person's draft, `from`
comes from Flickr (never the page), and the store's role and state checks
turn into 400 and 403 answers."""

import datetime as dt
import threading

import pytest

from labeler import create_app
from labeling.flickr import Reader
from labeling.store import Store
from test_flickr import SITE, FakeFlickr, flickr_photo, flickr_set

PEOPLE = {
    "ann": {"name": "Ann", "roles": ["label", "review"]},
    "lucas": {"name": "Lucas", "roles": ["label", "review", "apply"]},
    "viewer": {"name": "Viewer", "roles": []},
}
DATE = {"date": "1993-03", "granularity": 4}


class Clock:
    def __init__(self):
        self.t = dt.datetime(2026, 12, 28, 20, 0, tzinfo=dt.timezone.utc)

    def __call__(self):
        self.t += dt.timedelta(seconds=1)
        return self.t


class Client:
    """A test client that remembers the last reply's label state."""
    def __init__(self, c):
        self.c = c

    def get(self, *a, **k):
        return self.c.get(*a, **k)

    def post(self, url, **body):
        return self.c.post(url, json=body)

    def delete(self, url):
        return self.c.delete(url)

    def label(self):
        return self.c.get("/api/label-state").json["label"]

    def change(self, **body):
        body.setdefault("target", "photo")
        body.setdefault("album", "9")
        body.setdefault("id", "1")
        return self.c.post("/api/changes", json=body)


@pytest.fixture
def world(tmp_path):
    """One app per person, sharing a labels folder (as after git pull) and Flickr."""
    fake = FakeFlickr(
        [flickr_set("9"), flickr_set("8", title="Unlabeled", desc="")],
        {"9": [flickr_photo("1"),
               flickr_photo("2", title="", description={"_content": ""}, tags="", datetakenunknown="1")],
         "8": [flickr_photo("3", title="Unlabeled")]})
    clock = Clock()
    labels = tmp_path / "labels"

    def make(person):
        reader = Reader(SITE, tmp_path / "cache", fetch=fake)
        app = create_app(reader, Store(labels, PEOPLE, person, clock=clock))
        return Client(app.test_client())

    return {p: make(p) for p in PEOPLE}


@pytest.fixture
def ann(world):
    return world["ann"]


def photo_change(label, key):
    return next(c for c in label["changes"] if c["key"] == key)


# ---------------------------------------------------------------------- edits

def test_the_first_edit_starts_a_draft_named_after_the_album(ann):
    assert ann.label()["current"] is None
    r = ann.change(field="title", to="  Roof framing ")
    assert r.status_code == 200
    label = r.json["label"]
    [batch] = label["batches"]
    assert batch["label"] == "Camelot" and batch["status"] == "draft"
    assert label["current"] == batch["id"]
    c = photo_change(label, "photo/1/title")
    assert (c["from"], c["to"]) == ("Roof work", "Roof framing")


def test_from_comes_from_flickr_not_the_page(ann):
    ann.change(field="title", to="New", **{"from": "something the page made up"})
    assert photo_change(ann.label(), "photo/1/title")["from"] == "Roof work"


def test_setting_a_field_back_to_flickrs_value_drops_it(ann):
    ann.change(field="title", to="New")
    ann.change(field="title", to="Roof work")
    assert ann.label()["changes"] == []


def test_every_kind_of_field(ann):
    ann.change(id="2", field="date_taken", to=DATE)
    ann.change(id="2", field="credit", to={"type": "photo", "name": "Joe Holmes"})
    ann.change(id="2", field="digitized", to={"choice": "other", "note": "phone, then cropped"})
    ann.change(id="2", field="item", to="Slide box 3")
    ann.change(id="2", field="description", to="Framing")
    keys = {c["key"] for c in ann.label()["changes"]}
    assert keys == {f"photo/2/{f}" for f in ("date_taken", "credit", "digitized", "item", "description")}
    assert photo_change(ann.label(), "photo/2/date_taken")["from"] is None


def test_clearing_a_value(ann):
    ann.change(field="credit", to=None)
    c = photo_change(ann.label(), "photo/1/credit")
    assert c["from"] == {"type": "photo", "name": "Joe Holmes"} and c["to"] is None


def test_several_photos_at_once(ann):
    r = ann.change(id=None, ids=["1", "2"], field="item", to="Slide box 3")
    assert r.status_code == 200
    assert {c["key"] for c in r.json["label"]["changes"]} == {"photo/1/item", "photo/2/item"}


def test_album_fields_use_the_album_as_from(ann):
    r = ann.change(target="album", id="8", field="title", to="Camelot construction")
    c = photo_change(r.json["label"], "album/8/title")
    assert (c["from"], c["to"]) == ("Unlabeled", "Camelot construction")


def test_bad_values_are_400_and_start_no_draft(ann):
    for body in (dict(field="date_taken", to={"date": "1993-13", "granularity": 4}),
                 dict(field="description", to="Framing.\n\nPhoto: Joe."),
                 dict(field="colour", to="red"),
                 dict(target="album", field="date_taken", to=DATE),
                 dict(field="title")):
        r = ann.change(**body)
        assert r.status_code == 400 and r.json["error"], body
    assert ann.label()["batches"] == []


def test_unknown_photo_is_404(ann):
    assert ann.change(id="404", field="title", to="x").status_code == 404
    assert ann.change(album="404", field="title", to="x").status_code == 404


def test_someone_without_the_label_role_cant_edit(world):
    r = world["viewer"].change(field="title", to="New")
    assert r.status_code == 403 and "label" in r.json["error"]
    assert world["viewer"].label()["batches"] == []


def test_not_json_is_400(ann):
    assert ann.c.post("/api/changes", data="nope").status_code == 400


# ----------------------------------------------------------------------- tags

def test_adding_and_removing_tags(ann):
    r = ann.post("/api/tags", album="9", id="2", tag="Ice climbing", action="add")
    assert r.status_code == 200
    assert photo_change(r.json["label"], "photo/2/tags_add/iceclimbing")["to"] == "Ice climbing"
    r = ann.post("/api/tags", album="9", id="1", tag="hiking", action="remove")
    assert photo_change(r.json["label"], "photo/1/tags_remove/hiking")["from"] == "hiking"


def test_adding_then_removing_a_tag_cancels(ann):
    ann.post("/api/tags", album="9", id="2", tag="camelot", action="add")
    r = ann.post("/api/tags", album="9", id="2", tag="Camelot", action="remove")
    assert r.status_code == 200 and r.json["label"]["changes"] == []


def test_removing_a_tag_twice_then_adding_it_back(ann):
    ann.post("/api/tags", album="9", id="1", tag="hiking", action="remove")
    r = ann.post("/api/tags", album="9", id="1", tag="hiking", action="add")
    assert r.status_code == 200 and r.json["label"]["changes"] == []


def test_tag_mistakes(ann):
    assert ann.post("/api/tags", album="9", id="1", tag="hiking", action="add").status_code == 400      # already there
    assert ann.post("/api/tags", album="9", id="2", tag="hiking", action="remove").status_code == 400   # not there
    assert ann.post("/api/tags", album="9", id="1", tag="a:b", action="add").status_code == 400
    assert ann.post("/api/tags", album="9", id="1", tag="x", action="toggle").status_code == 400
    assert ann.post("/api/tags", album="9", id="404", tag="x", action="add").status_code == 404
    assert ann.label()["batches"] == []   # none of that started a draft


def test_a_tag_change_for_several_photos_skips_those_that_dont_need_it(ann):
    r = ann.post("/api/tags", album="9", ids=["2", "1"], tag="hiking", action="add")   # photo 1 already has it
    assert r.status_code == 200
    assert {c["key"] for c in r.json["label"]["changes"]} == {"photo/2/tags_add/hiking"}
    r = ann.post("/api/tags", album="9", ids=["1", "2"], tag="camelot", action="remove")   # photo 2 has no camelot
    assert "photo/1/tags_remove/camelot" in {c["key"] for c in r.json["label"]["changes"]}


def test_a_tag_change_nobody_needs_is_400(ann):
    r = ann.post("/api/tags", album="9", ids=["1"], tag="hiking", action="add")
    assert r.status_code == 400 and "already has" in r.json["error"]
    r = ann.post("/api/tags", album="9", ids=["1", "1"], tag="hiking", action="add")
    assert r.status_code == 400 and "none of the selected" in r.json["error"]
    assert ann.label()["changes"] == []


# ------------------------------------------------------------------ undo, notes

def test_undo_takes_a_change_out(ann):
    ann.change(field="title", to="New")
    ann.change(field="item", to="Box 1")
    r = ann.delete("/api/changes?key=photo/1/title")
    assert {c["key"] for c in r.json["label"]["changes"]} == {"photo/1/item"}
    r = ann.post("/api/tags", album="9", id="2", tag="camelot", action="add")
    r = ann.delete("/api/changes?key=photo/2/tags_add/camelot")
    assert {c["key"] for c in r.json["label"]["changes"]} == {"photo/1/item"}


def test_undo_several_changes_at_once(ann):
    ann.change(ids=["1", "2"], id=None, field="item", to="Box 1")
    ann.change(field="title", to="New")
    r = ann.delete("/api/changes?key=photo/1/item&key=photo/2/item")
    assert {c["key"] for c in r.json["label"]["changes"]} == {"photo/1/title"}
    assert ann.delete("/api/changes").status_code == 400


def test_undo_with_nothing_to_undo(ann):
    assert ann.delete("/api/changes?key=photo/1/title").status_code == 404
    assert ann.delete("/api/changes?key=nonsense").status_code == 400


def test_notes_go_with_the_draft(ann):
    ann.change(field="title", to="New")
    r = ann.post("/api/notes", target="photo", id="1", text=" Group 'roof' under Program? ")
    assert r.json["label"]["notes"] == {"photo/1": "Group 'roof' under Program?"}
    r = ann.post("/api/notes", target="photo", id="1", text="")
    assert r.json["label"]["notes"] == {}
    assert ann.post("/api/notes", target="tag", id="1", text="x").status_code == 400


def test_an_empty_note_doesnt_start_a_draft(ann):
    ann.post("/api/notes", target="photo", id="1", text="")
    assert ann.label()["batches"] == []


# ----------------------------------------------------------- batches and drafts

def test_submit_then_the_next_edit_starts_a_fresh_draft(ann):
    first = ann.change(field="title", to="New").json["label"]["current"]
    r = ann.post(f"/api/batches/{first}/submit")
    assert r.status_code == 200 and r.json["label"]["current"] is None
    assert r.json["label"]["batches"][0]["status"] == "submitted"
    second = ann.change(field="item", to="Box 1").json["label"]["current"]
    assert second and second != first
    # The submitted change is still listed, with its batch, for "you suggested".
    changes = {c["key"]: c for c in ann.label()["changes"]}
    assert changes["photo/1/title"]["batch"] == first and changes["photo/1/title"]["batch_status"] == "submitted"
    assert changes["photo/1/item"]["batch"] == second


def test_submitting_an_empty_draft_is_refused(ann):
    bid = ann.post("/api/batches", label="Empty").json["label"]["current"]
    r = ann.post(f"/api/batches/{bid}/submit")
    assert r.status_code == 403 and "nothing" in r.json["error"]


def test_a_submitted_batch_cant_be_edited_until_reopened(ann):
    first = ann.change(field="title", to="New").json["label"]["current"]
    ann.post(f"/api/batches/{first}/submit")
    r = ann.delete(f"/api/changes?key=photo/1/title&batch={first}")
    assert r.status_code == 403 and "reopen" in r.json["error"]


def test_reopening_makes_that_batch_the_one_edits_go_into(ann):
    a = ann.change(field="title", to="New").json["label"]["current"]
    ann.post(f"/api/batches/{a}/submit")
    b = ann.change(album="8", id="3", field="title", to="Other").json["label"]["current"]
    assert b != a
    r = ann.post(f"/api/batches/{a}/reopen")
    assert r.json["label"]["current"] == a
    # B stays a draft, and edits now go into A.
    statuses = {x["id"]: x["status"] for x in r.json["label"]["batches"]}
    assert statuses == {a: "draft", b: "draft"}
    r = ann.change(field="item", to="Box 1")
    assert photo_change(r.json["label"], "photo/1/item")["batch"] == a


def test_continue_editing_and_starting_a_new_batch(ann):
    a = ann.change(field="title", to="New").json["label"]["current"]
    b = ann.post("/api/batches", label="Unlabeled 2").json["label"]["current"]
    assert b != a
    assert ann.change(field="item", to="Box 1").json["label"]["current"] == b
    assert ann.post(f"/api/batches/{a}/continue").json["label"]["current"] == a
    assert photo_change(ann.change(field="item", to="Box 2").json["label"], "photo/1/item")["batch"] == a


def test_continue_only_works_on_a_draft(ann):
    a = ann.change(field="title", to="New").json["label"]["current"]
    ann.post(f"/api/batches/{a}/submit")
    assert ann.post(f"/api/batches/{a}/continue").status_code == 403


def test_rename_and_withdraw(ann):
    a = ann.change(field="title", to="New").json["label"]["current"]
    r = ann.post(f"/api/batches/{a}/rename", label="Roof photos")
    assert r.json["label"]["batches"][0]["label"] == "Roof photos"
    r = ann.post(f"/api/batches/{a}/withdraw")
    assert r.json["label"]["batches"][0]["status"] == "withdrawn"
    assert r.json["label"]["changes"] == [] and r.json["label"]["current"] is None
    assert ann.post(f"/api/batches/{a}/explode").status_code == 404
    assert ann.post("/api/batches/nope/submit").status_code == 404


def test_people_only_see_and_change_their_own_batches(world):
    a = world["ann"].change(field="title", to="New").json["label"]["current"]
    assert world["lucas"].label()["batches"] == []
    assert world["lucas"].post(f"/api/batches/{a}/withdraw").status_code == 403


# ------------------------------------------------------------ other people

def test_other_peoples_open_changes_are_listed_by_key(world):
    world["lucas"].change(field="date_taken", to=DATE, id="2")
    world["lucas"].post("/api/tags", album="9", id="2", tag="Camelot", action="add")
    others = world["ann"].label()["others"]
    assert set(others) == {"photo/2/date_taken", "photo/2/tags_add/camelot"}
    assert others["photo/2/date_taken"][0]["author"] == "lucas"
    assert world["lucas"].label()["others"] == {}      # your own aren't "others"
    assert world["ann"].label()["changes"] == []


# ---------------------------------------------------------------- suggestions

def test_suggestions(world):
    ann = world["ann"]
    ann.post("/api/tags", album="9", id="2", tag="Ice climbing", action="add")
    ann.change(id="2", field="credit", to={"type": "provided", "name": "Sam Lee"})
    s = ann.get("/api/suggestions").json
    tags = {t["tag"]: t["count"] for t in s["tags"]}
    assert tags["camelot"] == 2 and tags["hiking"] == 2 and tags["iceclimbing"] == 0
    assert s["credits"] == ["Joe Holmes", "Sam Lee"]


# ---------------------------------------------------------------- concurrency

def test_simultaneous_saves_are_not_lost(ann):
    ann.change(field="title", to="New")        # start the draft so the threads share it
    # A real server handles requests on several threads; the test client is
    # not thread-safe, so each thread gets its own, and all share the app.
    app = ann.c.application
    errors = []

    def save(n):
        try:
            r = app.test_client().post("/api/changes", json={"target": "photo", "album": "9", "id": "2",
                                                                "field": "item", "to": f"Box {n}"})
            r2 = app.test_client().post("/api/tags", json={"album": "9", "id": "2", "tag": f"tag{n}", "action": "add"})
            assert r.status_code == 200 and r2.status_code == 200
        except Exception as e:   # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=save, args=(n,)) for n in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    keys = {c["key"] for c in ann.label()["changes"]}
    assert {f"photo/2/tags_add/tag{n}" for n in range(12)} <= keys    # no tag lost
    assert len(ann.label()["batches"]) == 1                            # and still one draft


# ------------------------------------------------------------- apply to album

def photos_with_values(world_client):
    return world_client.label()["changes"]


def test_apply_credit_and_history_to_every_photo(ann):
    r = ann.post("/api/apply-to-album", album="9", fields={
        "credit": {"type": "provided", "name": "Sam Lee"},
        "digitized": {"choice": "slidescan", "note": ""}})
    assert r.status_code == 200
    assert r.json["photos"] == 2
    # photo 1 already has a credit (Joe Holmes), so it keeps it; photo 2 has none.
    assert r.json["applied"]["credit"] == {"set": 1, "kept": 1, "same": 0}
    assert r.json["applied"]["digitized"] == {"set": 2, "kept": 0, "same": 0}
    keys = {c["key"] for c in r.json["label"]["changes"]}
    assert keys == {"photo/2/credit", "photo/1/digitized", "photo/2/digitized"}
    assert [b["label"] for b in r.json["label"]["batches"]] == ["Camelot"]


def test_apply_with_overwrite_replaces_existing_values(ann):
    r = ann.post("/api/apply-to-album", album="9", overwrite=True,
                 fields={"credit": {"type": "provided", "name": "Sam Lee"}})
    assert r.json["applied"]["credit"] == {"set": 2, "kept": 0, "same": 0}
    c = photo_change(r.json["label"], "photo/1/credit")
    assert c["from"] == {"type": "photo", "name": "Joe Holmes"} and c["to"]["name"] == "Sam Lee"


def test_a_value_already_in_the_draft_is_kept_unless_overwriting(ann):
    ann.change(id="2", field="item", to="Box 1")
    r = ann.post("/api/apply-to-album", album="9", fields={"item": "Box 2"})
    assert r.json["applied"]["item"] == {"set": 1, "kept": 1, "same": 0}
    assert photo_change(r.json["label"], "photo/2/item")["to"] == "Box 1"     # still the labeler's own
    r = ann.post("/api/apply-to-album", album="9", fields={"item": "Box 2"}, overwrite=True)
    assert photo_change(r.json["label"], "photo/2/item")["to"] == "Box 2"


def test_applying_twice_reports_values_that_are_already_there(ann):
    fields = {"original": {"choice": "slide", "note": ""}}
    ann.post("/api/apply-to-album", album="9", fields=fields)
    r = ann.post("/api/apply-to-album", album="9", fields=fields)
    assert r.json["applied"]["original"] == {"set": 0, "kept": 0, "same": 2}


def test_apply_to_album_mistakes(ann):
    for body in (dict(album="9", fields={}),
                 dict(album="9"),
                 dict(album="9", fields={"title": "x"}),                       # not a field you apply to a whole album
                 dict(album="9", fields={"digitized": {"choice": "other", "note": ""}}),
                 dict(album="9", fields={"credit": {"type": "photo", "name": ""}})):
        assert ann.post("/api/apply-to-album", **body).status_code == 400, body
    assert ann.post("/api/apply-to-album", album="404", fields={"item": "x"}).status_code == 404
    assert ann.label()["batches"] == []          # none of that started a draft


def test_apply_to_album_needs_the_label_role(world):
    r = world["viewer"].post("/api/apply-to-album", album="9", fields={"item": "Box"})
    assert r.status_code == 403


# ----------------------------------------------------------- album fields

def test_album_credit_and_description(ann):
    r = ann.change(target="album", id="9", field="credit", to={"type": "provided", "name": "Joe Holmes"})
    assert photo_change(r.json["label"], "album/9/credit")["from"] is None
    r = ann.change(target="album", id="9", field="description", to="Roof framing, March 1993.")
    assert r.status_code == 200
    r = ann.change(target="album", id="9", field="description", to="x\n\nPhoto: Bob.")
    assert r.status_code == 400
    r = ann.change(target="album", id="9", field="title", to="  ")
    assert r.status_code == 400                                                 # an album needs a title


# ----------------------------------------------------------- git note route

def test_git_status_outside_a_repository(ann):
    assert ann.get("/api/git-status").json == {"available": False}

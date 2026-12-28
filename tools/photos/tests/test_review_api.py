"""The review routes: the queue, one batch shown three ways (Flickr now, what
the labeler saw, what they propose), decisions, and tag housekeeping."""

import pytest

from labeler import create_app
from labeling.flickr import Reader
from labeling.store import Store
from test_flickr import SITE, FakeFlickr, flickr_photo, flickr_set
from test_labeling_api import DATE, PEOPLE, Client, Clock


@pytest.fixture
def world(tmp_path):
    """One app per person, sharing a labels folder and a fake Flickr the test
    can change ("fake")."""
    fake = FakeFlickr(
        [flickr_set("9"), flickr_set("8", title="Unlabeled", desc="")],
        {"9": [flickr_photo("1"),
               flickr_photo("2", title="", description={"_content": ""}, tags="", datetakenunknown="1")],
         "8": [flickr_photo("3", title="Unlabeled", tags="")]})
    clock = Clock()
    labels = tmp_path / "labels"

    def make(person):
        reader = Reader(SITE, tmp_path / "cache", fetch=fake)
        return Client(create_app(reader, Store(labels, PEOPLE, person, clock=clock)).test_client())

    out = {p: make(p) for p in PEOPLE}
    out["fake"] = fake
    return out


@pytest.fixture
def ann(world):
    return world["ann"]


@pytest.fixture
def lucas(world):
    return world["lucas"]


def submit(client, label=None):
    """Submit the person's current draft; returns its ID."""
    bid = client.label()["current"]
    if label:
        client.post(f"/api/batches/{bid}/rename", label=label)
    assert client.post(f"/api/batches/{bid}/submit").status_code == 200
    return bid


def ann_batch(ann):
    """Ann's batch: photo 2's title, date and a tag; photo 1 loses a tag; album 8 gets a title."""
    ann.change(id="2", field="title", to="Roof framing")
    ann.change(id="2", field="date_taken", to=DATE)
    ann.post("/api/tags", album="9", id="2", tag="Ice climbing", action="add")
    ann.post("/api/tags", album="9", id="1", tag="hiking", action="remove")
    ann.change(target="album", id="8", field="title", to="Camelot construction")
    ann.post("/api/notes", target="photo", id="2", text="From the slide box")
    return submit(ann)


def changes_of(detail):
    return {c["key"]: c for item in detail["items"] for c in item["changes"]}


def decide(client, bid, *decisions):
    return client.post(f"/api/review/{bid}/decide", decisions=[
        dict(zip(("key", "decision", "value", "note"), d)) for d in decisions])


# ---------------------------------------------------------------------- queue

def test_the_queue_lists_batches_waiting_for_review(ann, lucas):
    draft = ann.change(field="title", to="Draft only").json["label"]["current"]
    ann.post(f"/api/batches/{draft}/withdraw")
    first = ann_batch(ann)
    lucas.change(album="8", id="3", field="title", to="Roof")
    second = submit(lucas)
    lucas.change(field="item", to="Box 1")                  # a draft: not listed

    q = ann.get("/api/review").json["batches"]
    assert [b["id"] for b in q] == [second, first]          # newest first
    assert [b["mine"] for b in q] == [False, True]
    assert q[1]["albums"] == ["Camelot", "Unlabeled"] and q[1]["count"] == 5
    assert q[0]["albums"] == ["Unlabeled"]
    assert q[1]["status"] == "submitted" and q[1]["open"]


def test_decided_batches_leave_the_queue(ann, lucas):
    bid = ann_batch(ann)
    lucas.post(f"/api/review/{bid}/remaining", action="accept")
    assert lucas.get("/api/review").json["batches"] == []
    assert lucas.get(f"/api/review/{bid}").status_code == 200   # still viewable


def test_changes_requested_stays_in_the_queue(ann, lucas):
    bid = ann_batch(ann)
    lucas.post(f"/api/review/{bid}/request-changes", note="Split by album, please")
    [b] = lucas.get("/api/review").json["batches"]
    assert b["status"] == "changes_requested" and b["requests"][0]["note"] == "Split by album, please"


def test_review_needs_the_review_or_apply_role(ann, world):
    bid = ann_batch(ann)
    for url in ("/api/review", f"/api/review/{bid}"):
        assert world["viewer"].get(url).status_code == 403
    r = world["viewer"].post(f"/api/review/{bid}/remaining", action="accept")
    assert r.status_code == 403


# ------------------------------------------------------------------ one batch

def test_a_batch_three_ways(ann, lucas):
    bid = ann_batch(ann)
    d = lucas.get(f"/api/review/{bid}?refresh=1").json
    assert d["batch"]["author"] == "ann" and not d["batch"]["mine"]
    # The album first, then photos in album order.
    assert [(i["target"], i["id"]) for i in d["items"]] == [("album", "8"), ("photo", "1"), ("photo", "2")]
    p2 = d["items"][2]
    assert p2["album"] == {"id": "9", "title": "Camelot"} and p2["thumb"] == "https://img/2_q.jpg"
    assert p2["note"] == "From the slide box"

    c = changes_of(d)
    title = c["photo/2/title"]
    assert (title["now"], title["from"], title["to"]) == ("", "", "Roof framing")
    assert title["state"] == "pending" and not title["flickr_changed"] and title["others"] == []
    tag = c["photo/2/tags_add/iceclimbing"]
    assert (tag["now"], tag["from"], tag["to"]) == (None, None, "Ice climbing")
    gone = c["photo/1/tags_remove/hiking"]
    assert (gone["now"], gone["from"], gone["to"]) == ("hiking", "hiking", None)
    assert c["album/8/title"]["now"] == "Unlabeled"


def test_a_change_on_flickr_since_is_flagged_once_flickr_is_read_again(ann, lucas, world):
    bid = ann_batch(ann)
    fake = world["fake"]
    fake.photos["9"][1]["title"] = "Someone fixed it on Flickr"
    fake.photos["9"][1]["tags"] = "iceclimbing"
    fake.photos["9"][0]["tags"] = "camelot"                         # hiking removed on Flickr

    stale = changes_of(lucas.get(f"/api/review/{bid}").json)         # the hour-long cache
    assert not stale["photo/2/title"]["flickr_changed"]

    fresh = changes_of(lucas.get(f"/api/review/{bid}?refresh=1").json)
    assert fresh["photo/2/title"]["flickr_changed"]
    assert fresh["photo/2/title"]["now"] == "Someone fixed it on Flickr"
    assert fresh["photo/2/tags_add/iceclimbing"]["flickr_changed"]    # already has it
    assert fresh["photo/1/tags_remove/hiking"]["flickr_changed"]      # already gone
    assert not fresh["photo/2/date_taken"]["flickr_changed"]


def test_another_open_batch_changing_the_same_field_is_shown(ann, lucas):
    bid = ann_batch(ann)
    lucas.change(id="2", field="title", to="Roof")                    # lucas's draft
    c = changes_of(ann.get(f"/api/review/{bid}").json)
    [other] = c["photo/2/title"]["others"]
    assert (other["author"], other["to"], other["batch_status"]) == ("lucas", "Roof", "draft")
    assert c["photo/2/date_taken"]["others"] == []


def test_a_photo_no_longer_on_flickr(ann, lucas, world):
    bid = ann_batch(ann)
    del world["fake"].photos["9"][1]
    d = lucas.get(f"/api/review/{bid}?refresh=1").json
    gone = d["items"][-1]
    assert gone["id"] == "2" and not gone["found"] and gone["album"] is None
    assert not changes_of(d)["photo/2/title"]["flickr_changed"]


def test_an_unknown_batch_is_404(lucas):
    assert lucas.get("/api/review/nope").status_code == 404
    assert decide(lucas, "nope", ("photo/1/title", "approve")).status_code == 404


# ------------------------------------------------------------------ decisions

def test_decisions_come_back_in_the_reply(ann, lucas):
    bid = ann_batch(ann)
    r = decide(lucas, bid,
               ("photo/2/title", "approve"),
               ("photo/2/date_taken", "edit", {"date": "1993", "granularity": 8}, "Only sure of the year"),
               ("photo/2/tags_add/iceclimbing", "reject"),
               ("album/8/title", "send_back", None, "Which year?"))
    assert r.status_code == 200
    c = changes_of(r.json)
    assert c["photo/2/title"]["state"] == "approved" and c["photo/2/title"]["by"] == "lucas"
    assert c["photo/2/date_taken"]["value"] == {"date": "1993", "granularity": 8}
    assert c["photo/2/date_taken"]["note"] == "Only sure of the year"
    assert c["photo/2/tags_add/iceclimbing"]["state"] == "rejected"
    assert c["album/8/title"]["state"] == "sent_back"
    assert r.json["batch"]["status"] == "changes_requested"
    # ...and the labeler sees them in My batches.
    [b] = ann.label()["batches"]
    assert b["status"] == "changes_requested" and b["counts"]["approved"] == 2


def test_clearing_a_decision(ann, lucas):
    bid = ann_batch(ann)
    decide(lucas, bid, ("photo/2/title", "reject"))
    r = decide(lucas, bid, ("photo/2/title", "clear"))
    assert changes_of(r.json)["photo/2/title"]["state"] == "pending"
    assert r.json["batch"]["status"] == "submitted"


def test_decision_mistakes(ann, lucas):
    bid = ann_batch(ann)
    for body in ({}, {"decisions": []}, {"decisions": "approve"}, {"decisions": [{"key": "photo/2/title"}]},
                 {"decisions": [{"key": "photo/2/title", "decision": "approve", "note": 5}]}):
        assert lucas.post(f"/api/review/{bid}/decide", **body).status_code == 400, body
    assert decide(lucas, bid, ("photo/2/title", "shrug")).status_code == 400
    assert decide(lucas, bid, ("photo/2/title", "send_back")).status_code == 400            # needs a note
    assert decide(lucas, bid, ("photo/2/tags_add/iceclimbing", "edit", "x")).status_code == 400
    assert decide(lucas, bid, ("photo/2/date_taken", "edit", {"date": "1993-13", "granularity": 4})).status_code == 400
    assert decide(lucas, bid, ("photo/2/item", "approve")).status_code == 404               # not in the batch
    # One bad decision means none are written.
    r = decide(lucas, bid, ("photo/2/title", "approve"), ("photo/2/title2", "approve"))
    assert r.status_code == 404
    assert changes_of(lucas.get(f"/api/review/{bid}").json)["photo/2/title"]["state"] == "pending"


def test_a_draft_cant_be_reviewed(ann, lucas):
    bid = ann.change(field="title", to="New").json["label"]["current"]
    assert decide(lucas, bid, ("photo/1/title", "approve")).status_code == 403


def test_reviewing_your_own_batch_is_allowed(ann):
    bid = ann_batch(ann)
    r = decide(ann, bid, ("photo/2/title", "approve"))
    assert r.status_code == 200 and r.json["batch"]["mine"]
    assert changes_of(r.json)["photo/2/title"]["by"] == "ann"


# ---------------------------------------------------- accept / reject remaining

def test_accept_remaining_for_one_photo_then_reject_the_rest(ann, lucas):
    bid = ann_batch(ann)
    decide(lucas, bid, ("photo/2/title", "reject"))
    r = lucas.post(f"/api/review/{bid}/remaining", action="accept", target="photo", id="2")
    assert r.json["decided"] == 2                                     # date and tag; the rejection stands
    c = changes_of(r.json)
    assert c["photo/2/title"]["state"] == "rejected" and c["photo/2/date_taken"]["state"] == "approved"
    r = lucas.post(f"/api/review/{bid}/remaining", action="reject")
    assert r.json["decided"] == 2                                     # photo 1's tag and the album title
    assert r.json["batch"]["status"] == "approved"                     # partly approved
    assert lucas.post(f"/api/review/{bid}/remaining", action="reject").json["decided"] == 0


def test_remaining_mistakes(ann, lucas):
    bid = ann_batch(ann)
    assert lucas.post(f"/api/review/{bid}/remaining", action="maybe").status_code == 400
    assert lucas.post(f"/api/review/{bid}/remaining", action="accept", target="photo").status_code == 400
    assert lucas.post(f"/api/review/{bid}/remaining", action="accept", target="tag", id="2").status_code == 400


# ------------------------------------------------------------- request changes

def test_request_changes_needs_a_note(ann, lucas):
    bid = ann_batch(ann)
    assert lucas.post(f"/api/review/{bid}/request-changes", note="  ").status_code == 400
    r = lucas.post(f"/api/review/{bid}/request-changes", note="Please add dates")
    assert r.json["batch"]["status"] == "changes_requested"
    assert ann.label()["batches"][0]["requests"][0]["note"] == "Please add dates"


# ------------------------------------------------------------------- the cycle

def test_submit_review_resubmit(ann, lucas):
    """Ann submits; Lucas approves some and sends one back; Ann fixes it and
    resubmits; the earlier approval carries over, marked as earlier."""
    bid = ann_batch(ann)
    decide(lucas, bid, ("photo/2/title", "approve"), ("photo/2/date_taken", "send_back", None, "Which March?"))
    assert ann.label()["batches"][0]["status"] == "changes_requested"

    ann.post(f"/api/batches/{bid}/reopen")
    ann.change(id="2", field="date_taken", to={"date": "1993-03-14", "granularity": 0})
    ann.post(f"/api/batches/{bid}/submit")

    [queued] = lucas.get("/api/review").json["batches"]
    assert queued["id"] == bid and queued["revision"] == 2 and queued["status"] == "in_review"
    c = changes_of(lucas.get(f"/api/review/{bid}").json)
    assert c["photo/2/title"]["state"] == "approved" and c["photo/2/title"]["earlier"]
    assert c["photo/2/date_taken"]["state"] == "pending" and not c["photo/2/date_taken"]["earlier"]
    r = lucas.post(f"/api/review/{bid}/remaining", action="accept")
    assert r.json["batch"]["status"] == "approved"
    assert ann.label()["batches"][0]["status"] == "approved"


# ------------------------------------------------------------ tag housekeeping

def test_housekeeping(ann, lucas, world):
    fake = world["fake"]
    fake.photos["9"][0]["tags"] = "camelot hiking construction 1993 highlight"
    fake.photos["9"][1]["tags"] = "construction"
    # Two photos already say "other: WS photo contest" (in different spellings).
    for p, note in ((fake.photos["9"][0], "WS photo contest"), (fake.photos["8"][0], "ws photo contest.")):
        p["machine_tags"] = "mitoc:acquired=other mitoc:acquirednote=wsphotocontest"
        fake.info[p["id"]] = ["mitoc:acquired=other", f'mitoc:acquirednote="{note}"']
    lucas.get("/api/albums?refresh=1")

    ann.post("/api/tags", album="9", id="2", tag="Hiking", action="add")           # grouped: not listed
    ann.post("/api/tags", album="9", id="2", tag="Mt Washington", action="add")
    ann.change(id="2", field="acquired", to={"choice": "other", "note": "Found at Camelot"})
    lucas.change(album="8", id="3", field="acquired", to={"choice": "other", "note": "found at camelot"})
    lucas.post("/api/tags", album="8", id="3", tag="mt washington", action="add")

    h = ann.get("/api/housekeeping").json
    ungrouped = {r["tag"]: (r["on_flickr"], r["pending"]) for r in h["ungrouped"]}
    assert ungrouped == {"construction": (2, 0), "mtwashington": (0, 2)}              # no year, no highlight
    assert [(r["tag"], r["typed"]) for r in h["unlabeled"]] == [("mtwashington", "Mt Washington")]
    notes = {(n["field"], n["note"].lower().rstrip(".")): (n["on_flickr"], n["pending"]) for n in h["other_notes"]}
    assert notes == {("acquired", "ws photo contest"): (2, 0), ("acquired", "found at camelot"): (0, 2)}
    assert h["groups"] == ["Activity", "Place"]


def test_housekeeping_skips_withdrawn_and_rejected(ann, lucas):
    ann.post("/api/tags", album="9", id="2", tag="Mt Washington", action="add")
    bid = submit(ann)
    decide(lucas, bid, ("photo/2/tags_add/mtwashington", "reject"))
    lucas.post("/api/tags", album="9", id="2", tag="Big Slide", action="add")
    lucas.post(f"/api/batches/{lucas.label()['current']}/withdraw")
    h = ann.get("/api/housekeeping").json
    assert h["ungrouped"] == [] and h["unlabeled"] == []


# --------------------------------------------------------------------- status

def test_status(ann):
    s = ann.get("/api/status").json
    assert (s["me"], s["roles"]) == ("ann", ["label", "review"])
    assert s["git"] == {"available": False} and s["flickr_fetched_at"] is None
    ann.get("/api/albums")
    assert ann.get("/api/status").json["flickr_fetched_at"] is not None

import datetime as dt
import json

import pytest

from labeling.fields import InvalidValue
from labeling.store import NotAllowed, Store, load_people, load_me

PEOPLE = {
    "ann": {"name": "Ann", "roles": ["label", "review"]},
    "lucas": {"name": "Lucas", "roles": ["label", "review", "apply"]},
    "viewer": {"name": "Viewer", "roles": []},
}
DATE = {"date": "1993-03", "granularity": 4}


class Clock:
    """Each call is one second after the last, so events have a clear order."""
    def __init__(self):
        self.t = dt.datetime(2026, 12, 28, 20, 0, tzinfo=dt.timezone.utc)

    def __call__(self):
        self.t += dt.timedelta(seconds=1)
        return self.t


@pytest.fixture
def stores(tmp_path):
    """One Store per person, sharing the same folder (as after git pull) and clock."""
    clock = Clock()
    return {p: Store(tmp_path / "labels", PEOPLE, p, clock=clock) for p in PEOPLE}


@pytest.fixture
def ann(stores):
    return stores["ann"]


@pytest.fixture
def lucas(stores):
    return stores["lucas"]


def submitted_batch(store):
    """A batch with a title, a date and a tag for photo 1, submitted."""
    b = store.create_batch("Unlabeled 3")
    store.set_change(b["id"], "photo", "1", "title", "", "Camelot roof")
    store.set_change(b["id"], "photo", "1", "date_taken", None, DATE)
    store.add_tag(b["id"], "1", "camelot")
    store.submit(b["id"])
    return b["id"]


# ------------------------------------------------------------------ settings

def test_load_settings(tmp_path):
    (tmp_path / "roles.yml").write_text("people:\n  ann:\n    roles: [label]\n")
    (tmp_path / "local.yml").write_text("me: ann\n")
    assert load_people(tmp_path / "roles.yml") == {"ann": {"name": "ann", "roles": ["label"]}}
    assert load_me(tmp_path / "local.yml") == "ann"
    with pytest.raises(FileNotFoundError, match="local.example.yml"):
        load_me(tmp_path / "missing.yml")
    (tmp_path / "roles.yml").write_text("people:\n  ann:\n    roles: [admin]\n")
    with pytest.raises(ValueError):
        load_people(tmp_path / "roles.yml")


def test_the_repo_roles_file_loads():
    people = load_people()
    assert any("apply" in p["roles"] for p in people.values())


def test_unknown_person(tmp_path):
    with pytest.raises(NotAllowed):
        Store(tmp_path, PEOPLE, "mallory")


# ------------------------------------------------------------------ labeling

def test_batch_ids_are_per_person_per_day(ann, lucas):
    assert ann.create_batch()["id"] == "ann-20261228-1"
    assert ann.create_batch()["id"] == "ann-20261228-2"
    assert lucas.create_batch()["id"] == "lucas-20261228-1"


def test_set_and_drop_changes(ann):
    bid = ann.create_batch()["id"]
    ann.set_change(bid, "photo", "1", "title", "Old", "New")
    ann.set_change(bid, "photo", "1", "title", "Something else", "Newer")
    assert ann.batch(bid)["photos"]["1"]["title"] == {"from": "Old", "to": "Newer"}   # keeps what was seen first
    ann.set_change(bid, "photo", "1", "title", "Old", "Old")
    assert ann.batch(bid)["photos"] == {}                                               # back to the start: no change
    ann.set_change(bid, "album", "72", "title", "Unlabeled", "Camelot, 1993")
    ann.drop_change(bid, "album/72/title")
    assert ann.batch(bid)["albums"] == {}


def test_invalid_values_are_not_saved(ann):
    bid = ann.create_batch()["id"]
    with pytest.raises(InvalidValue):
        ann.set_change(bid, "photo", "1", "date_taken", None, {"date": "1993", "granularity": 0})
    assert ann.batch(bid)["photos"] == {}


def test_tags_add_and_remove_cancel_out(ann):
    bid = ann.create_batch()["id"]
    ann.add_tag(bid, "1", "Ice climbing")
    ann.add_tag(bid, "1", "iceclimbing")                  # same tag: not added twice
    ann.remove_tag(bid, "1", "oldtag")
    assert ann.batch(bid)["photos"]["1"] == {"tags_add": ["Ice climbing"], "tags_remove": ["oldtag"]}
    ann.remove_tag(bid, "1", "iceclimbing")               # cancels the addition
    ann.add_tag(bid, "1", "oldtag")                       # cancels the removal
    assert ann.batch(bid)["photos"] == {}


def test_only_the_author_edits(ann, lucas, stores):
    bid = ann.create_batch()["id"]
    with pytest.raises(NotAllowed):
        lucas.set_change(bid, "photo", "1", "title", "", "x")
    with pytest.raises(NotAllowed):
        stores["viewer"].create_batch()


def test_submit_and_reopen(ann):
    bid = ann.create_batch()["id"]
    with pytest.raises(NotAllowed, match="nothing"):
        ann.submit(bid)
    ann.set_change(bid, "photo", "1", "title", "", "x")
    ann.submit(bid)
    assert ann.batch(bid)["revision"] == 1
    assert ann.status(bid) == "submitted"
    with pytest.raises(NotAllowed, match="reopen"):
        ann.set_change(bid, "photo", "1", "title", "", "y")
    ann.reopen(bid)
    ann.set_change(bid, "photo", "1", "title", "", "y")
    ann.submit(bid)
    assert ann.batch(bid)["revision"] == 2


def test_files_are_sorted_readable_json(ann):
    bid = ann.create_batch("Unlabeled 3")["id"]
    text = (ann.dir / "batches" / f"{bid}.json").read_text()
    assert text.endswith("}\n") and '\n  "albums"' in text
    assert list(json.loads(text)) == sorted(json.loads(text))


# ----------------------------------------------------------------- reviewing

def test_cant_review_a_draft(ann, lucas):
    bid = ann.create_batch()["id"]
    ann.set_change(bid, "photo", "1", "title", "", "x")
    with pytest.raises(NotAllowed):
        lucas.decide(bid, "photo/1/title", "approve")


def test_review_states_and_batch_status(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "approve")
    assert ann.status(bid) == "in_review"
    lucas.decide(bid, "photo/1/date_taken", "edit", value={"date": "1993", "granularity": 8}, note="Too exact")
    lucas.decide(bid, "photo/1/tags_add/camelot", "reject")
    s = ann.summary(ann.batch(bid))
    assert s["status"] == "approved"
    assert s["counts"] == {"approved": 2, "rejected": 1}
    assert s["changes"]["photo/1/date_taken"]["value"] == {"date": "1993", "granularity": 8}
    assert s["changes"]["photo/1/date_taken"]["by"] == "lucas"


def test_reviews_go_in_the_reviewers_own_file(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "approve")
    ann.decide(bid, "photo/1/title", "reject")
    assert sorted(p.name for p in (ann.dir / "reviews").iterdir()) == [f"{bid}.ann.json", f"{bid}.lucas.json"]


def test_self_review_is_allowed_and_latest_decision_wins(ann, lucas):
    bid = submitted_batch(ann)
    ann.decide(bid, "photo/1/title", "approve")
    lucas.decide(bid, "photo/1/title", "reject")
    assert ann.summary(ann.batch(bid))["changes"]["photo/1/title"]["state"] == "rejected"
    ann.decide(bid, "photo/1/title", "approve")
    assert ann.summary(ann.batch(bid))["changes"]["photo/1/title"]["state"] == "approved"


def test_accept_remaining_for_one_photo_or_the_batch(ann, lucas):
    bid = ann.create_batch()["id"]
    ann.set_change(bid, "photo", "1", "title", "", "a")
    ann.set_change(bid, "photo", "2", "title", "", "b")
    ann.add_tag(bid, "2", "camelot")
    ann.submit(bid)
    assert lucas.accept_remaining(bid, "photo", "2") == 2
    assert lucas.summary(lucas.batch(bid))["counts"] == {"pending": 1, "approved": 2}
    assert lucas.accept_remaining(bid) == 1
    assert lucas.status(bid) == "approved"


def test_remaining_never_overturns_a_decision(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "reject")
    assert lucas.accept_remaining(bid) == 2
    assert lucas.summary(lucas.batch(bid))["changes"]["photo/1/title"]["state"] == "rejected"

    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "approve")
    lucas.decide(bid, "photo/1/date_taken", "edit", value={"date": "1993", "granularity": 8})
    assert lucas.reject_remaining(bid) == 1                                   # only the tag
    s = lucas.summary(lucas.batch(bid))
    assert s["counts"] == {"approved": 2, "rejected": 1}
    assert s["changes"]["photo/1/date_taken"]["value"] == {"date": "1993", "granularity": 8}
    assert s["status"] == "approved"                                          # partly approved
    assert lucas.reject_remaining(bid) == 0                                   # nothing left: no event written


def test_reject_remaining_for_one_photo(ann, lucas):
    bid = ann.create_batch()["id"]
    ann.set_change(bid, "photo", "1", "title", "", "a")
    ann.set_change(bid, "photo", "2", "title", "", "b")
    ann.submit(bid)
    assert lucas.reject_remaining(bid, "photo", "1") == 1
    assert lucas.summary(lucas.batch(bid))["counts"] == {"rejected": 1, "pending": 1}


def test_remaining_needs_the_review_role(ann, stores):
    bid = submitted_batch(ann)
    with pytest.raises(NotAllowed):
        stores["viewer"].accept_remaining(bid)
    with pytest.raises(NotAllowed):
        stores["viewer"].reject_remaining(bid)


def test_clearing_a_decision(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "reject")
    lucas.decide(bid, "photo/1/date_taken", "send_back", note="Which March?")
    assert ann.status(bid) == "changes_requested"
    lucas.decide_many(bid, {"photo/1/title": ("clear", None, ""), "photo/1/date_taken": ("clear", None, "")})
    s = ann.summary(ann.batch(bid))
    st = s["changes"]["photo/1/title"]
    assert (st["state"], st["value"], st["by"], st["note"]) == ("pending", "Camelot roof", "lucas", "")
    assert s["status"] == "submitted"                                         # nothing decided any more
    assert lucas.accept_remaining(bid) == 3                                   # cleared changes count as remaining


def test_clearing_an_edit_restores_the_labelers_value(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/date_taken", "edit", value={"date": "1993", "granularity": 8})
    lucas.decide(bid, "photo/1/date_taken", "clear")
    st = ann.summary(ann.batch(bid))["changes"]["photo/1/date_taken"]
    assert st["state"] == "pending" and st["value"] == DATE


def test_clear_takes_no_value_and_cant_undo_a_write(ann, lucas):
    bid = submitted_batch(ann)
    with pytest.raises(ValueError):
        lucas.decide(bid, "photo/1/title", "clear", value="x")
    lucas.accept_remaining(bid)
    lucas.record_apply(bid, {"photo/1/title": {"result": "applied", "old": "", "new": "Camelot roof"}})
    with pytest.raises(NotAllowed):
        lucas.decide(bid, "photo/1/title", "clear")


def test_send_back_then_resubmit(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "approve")
    with pytest.raises(InvalidValue):
        lucas.decide(bid, "photo/1/date_taken", "send_back")          # needs a note
    lucas.decide(bid, "photo/1/date_taken", "send_back", note="Which March?")
    assert ann.status(bid) == "changes_requested"

    ann.reopen(bid)
    ann.set_change(bid, "photo", "1", "date_taken", None, {"date": "1993-03-14", "granularity": 0})
    ann.submit(bid)
    s = ann.summary(ann.batch(bid))
    assert s["status"] == "in_review"
    assert s["changes"]["photo/1/title"]["state"] == "approved"       # unchanged: approval still counts
    assert s["changes"]["photo/1/title"]["revision"] == 1             # ...made on the first submission
    assert s["changes"]["photo/1/date_taken"]["state"] == "pending"   # changed: needs a new look
    assert s["changes"]["photo/1/date_taken"]["revision"] is None


def test_resubmitting_unchanged_clears_a_send_back(ann, lucas):
    bid = submitted_batch(ann)
    lucas.decide(bid, "photo/1/title", "send_back", note="Sure?")
    ann.reopen(bid)
    ann.submit(bid)
    assert ann.summary(ann.batch(bid))["changes"]["photo/1/title"]["state"] == "pending"


def test_request_changes_on_the_whole_batch(ann, lucas):
    bid = submitted_batch(ann)
    lucas.request_changes(bid, "Please split this into two albums' worth")
    s = ann.summary(ann.batch(bid))
    assert s["status"] == "changes_requested"
    assert s["requests"][0]["by"] == "lucas"
    ann.reopen(bid)
    ann.submit(bid)
    assert ann.status(bid) == "submitted"


def test_a_tag_cant_be_edited(ann, lucas):
    bid = submitted_batch(ann)
    with pytest.raises(InvalidValue):
        lucas.decide(bid, "photo/1/tags_add/camelot", "edit", value="yurt")


def test_people_without_review_cant_decide(ann, stores):
    bid = submitted_batch(ann)
    with pytest.raises(NotAllowed):
        stores["viewer"].decide(bid, "photo/1/title", "approve")


# ------------------------------------------------------------------ applying

def test_apply_flow(ann, lucas):
    bid = submitted_batch(ann)
    with pytest.raises(NotAllowed):
        lucas.record_apply(bid, {"photo/1/title": {"result": "applied"}})   # not approved yet
    lucas.accept_remaining(bid)
    with pytest.raises(NotAllowed):
        ann.record_apply(bid, {"photo/1/title": {"result": "applied"}})     # ann can't apply
    lucas.record_apply(bid, {
        "photo/1/title": {"result": "applied", "old": "", "new": "Camelot roof"},
        "photo/1/tags_add/camelot": {"result": "applied", "old": None, "new": "camelot"},
        "photo/1/date_taken": {"result": "conflict", "old": {"date": "1994", "granularity": 6}, "note": "Changed on Flickr"},
    })
    s = ann.summary(ann.batch(bid))
    assert s["status"] == "in_review"
    assert s["counts"] == {"applied": 2, "conflict": 1}

    with pytest.raises(NotAllowed):
        lucas.decide(bid, "photo/1/title", "reject")                         # already on Flickr
    ann.reopen(bid)
    with pytest.raises(NotAllowed):
        ann.set_change(bid, "photo", "1", "title", "", "Other")
    ann.submit(bid)

    assert lucas.accept_remaining(bid) == 1                                   # the conflict, looked at again
    lucas.record_apply(bid, {"photo/1/date_taken": {"result": "applied", "new": DATE}})
    assert ann.status(bid) == "applied"


def test_apply_error_leaves_it_approved(ann, lucas):
    bid = submitted_batch(ann)
    lucas.accept_remaining(bid)
    lucas.record_apply(bid, {"photo/1/title": {"result": "error", "note": "rate limited"}})
    st = ann.summary(ann.batch(bid))["changes"]["photo/1/title"]
    assert st["state"] == "approved" and st["error"] and st["note"] == "rate limited"


def test_applier_can_send_back(ann, lucas, stores):
    bid = submitted_batch(ann)
    ann.accept_remaining(bid)
    lucas.decide(bid, "photo/1/title", "send_back", note="Title looks like a filename")
    assert ann.status(bid) == "changes_requested"


# ------------------------------------------------------------- pending index

def test_pending_index(ann, lucas):
    first = submitted_batch(ann)
    other = lucas.create_batch()["id"]
    lucas.set_change(other, "photo", "1", "title", "", "Roof work")
    lucas.decide(first, "photo/1/tags_add/camelot", "reject")
    gone = lucas.create_batch()["id"]
    lucas.set_change(gone, "photo", "1", "title", "", "Withdrawn idea")
    lucas.withdraw(gone)

    index = ann.pending_index()
    assert [(e["batch"], e["to"], e["batch_status"]) for e in index["photo/1/title"]] == [
        (first, "Camelot roof", "in_review"), (other, "Roof work", "draft")]
    assert "photo/1/tags_add/camelot" not in index                            # rejected

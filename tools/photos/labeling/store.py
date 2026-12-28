"""Where suggestions, reviews and apply records are kept, and who may write them.

Everything is JSON under tools/photos/labels/, shared through git:

    batches/<batch>.json            a labeler's suggestions; written only by its author
    reviews/<batch>.<person>.json   one person's review decisions; written only by them
    applied/<batch>.<person>.json   what one person wrote to Flickr; written only by them

Because each file has one writer, two people never get a merge conflict in
label data. Review and apply files are lists of events that only grow. A
change's state is the latest event that still applies to it: an approval
stops counting if the labeler changes the value afterward, and "send back"
counts only until the batch is resubmitted.

The server does all reading and writing through Store, which also checks each
person's roles, so the same checks hold if the files are later replaced by a
database.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import tempfile
from pathlib import Path

import yaml

from . import fields as F

TOOL_DIR = Path(__file__).resolve().parent.parent    # tools/photos
ROLES = ("label", "review", "apply")
DECISIONS = ("approve", "edit", "reject", "send_back", "clear")
APPLY_RESULTS = ("applied", "conflict", "error")
_GROUP = {F.PHOTO: "photos", F.ALBUM: "albums"}
_PERSON = re.compile(r"^[a-z0-9][a-z0-9-]*$")

# A change's state, from its latest event.
_DECISION_STATE = {"approve": "approved", "edit": "approved", "reject": "rejected", "send_back": "sent_back",
                   "clear": "pending"}
# Changes still waiting for a reviewer: what "accept remaining" and "reject remaining" decide.
_UNDECIDED = ("pending", "conflict")
_APPLY_STATE = {"applied": "applied", "conflict": "conflict", "error": "approved"}


class NotAllowed(Exception):
    """This person may not do this, or not to a batch in this state."""


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def stamp(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ------------------------------------------------------------------- settings

def load_people(path: Path = TOOL_DIR / "roles.yml") -> dict:
    """{person: {"name": ..., "roles": [...]}} from roles.yml."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    people = data.get("people") or {}
    for pid, info in people.items():
        if not _PERSON.match(str(pid)):
            raise ValueError(f"roles.yml: {pid!r} must be lowercase letters, digits and dashes")
        bad = set(info.get("roles") or []) - set(ROLES)
        if bad:
            raise ValueError(f"roles.yml: {pid} has unknown roles {sorted(bad)}")
        info.setdefault("name", pid)
        info["roles"] = list(info.get("roles") or [])
    return people


def load_me(path: Path = TOOL_DIR / "local.yml") -> str:
    """Who is running the tool, from the gitignored local.yml."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: copy local.example.yml to local.yml and set `me`")
    me = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("me")
    if not me:
        raise ValueError(f"{path}: set `me` to your name in roles.yml")
    return str(me)


def open_store(tool_dir: Path = TOOL_DIR, labels_dir: Path | None = None, me: str | None = None) -> "Store":
    """The store for this machine. `labels_dir` and `me` override where labels
    are kept and who is using the tool (for trying the tool out without
    touching the real labels)."""
    tool_dir = Path(tool_dir)
    return Store(Path(labels_dir) if labels_dir else tool_dir / "labels",
                 load_people(tool_dir / "roles.yml"), me or load_me(tool_dir / "local.yml"))


# ---------------------------------------------------------------------- files

def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    """Write all of the file or none of it, so a crash can't leave half a file.
    Sorted keys and indentation keep git diffs readable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# -------------------------------------------------------------------- changes

def changes(batch: dict) -> list[dict]:
    """Every change in a batch, as
    {"key", "target", "id", "field", "tag", "from", "to"}.
    An added tag has from None; a removed tag has to None."""
    out = []
    for target, group in _GROUP.items():
        for tid, entry in sorted(batch[group].items()):
            for field, ch in sorted(entry.items()):
                if field == "tags_add":
                    out += [_change(target, tid, field, None, tag) for tag in ch]
                elif field == "tags_remove":
                    out += [_change(target, tid, field, tag, None) for tag in ch]
                else:
                    out.append(_change(target, tid, field, ch["from"], ch["to"]))
    return out


def _change(target, tid, field, from_, to):
    tag = (to if from_ is None else from_) if field in F.TAG_FIELDS else None
    return {"key": F.change_key(target, tid, field, tag), "target": target, "id": tid,
            "field": field, "tag": F.normalize_tag(tag) if tag else None, "from": from_, "to": to}


# ---------------------------------------------------------------------- store

class Store:
    def __init__(self, labels_dir, people: dict, me: str, clock=utcnow):
        if me not in people:
            raise NotAllowed(f"{me!r} is not in roles.yml")
        self.dir = Path(labels_dir)
        self.people = people
        self.me = me
        self.clock = clock

    # who can do what

    def can(self, role: str, person: str | None = None) -> bool:
        return role in self.people.get(person or self.me, {}).get("roles", [])

    def _require(self, *roles: str) -> None:
        if not any(self.can(r) for r in roles):
            raise NotAllowed(f"{self.me} needs the {' or '.join(roles)} role for this")

    def _now(self) -> str:
        return stamp(self.clock())

    # paths

    def _batch_path(self, bid):
        return self.dir / "batches" / f"{bid}.json"

    def _event_path(self, kind, bid, person):
        return self.dir / kind / f"{bid}.{person}.json"

    # reading

    def batch_ids(self) -> list[str]:
        folder = self.dir / "batches"
        return sorted(p.stem for p in folder.glob("*.json")) if folder.exists() else []

    def batch(self, bid: str) -> dict:
        path = self._batch_path(bid)
        if not path.exists():
            raise LookupError(f"no batch {bid}")
        return _read_json(path)

    def batches(self) -> list[dict]:
        return [self.batch(b) for b in self.batch_ids()]

    def events(self, bid: str) -> list[dict]:
        """Every review and apply event for a batch, oldest first, each with
        "kind" ("reviews" or "applied") and "person" added."""
        out = []
        for kind in ("reviews", "applied"):
            folder = self.dir / kind
            if not folder.exists():
                continue
            for path in sorted(folder.glob(f"{bid}.*.json")):
                data = _read_json(path)
                out += [dict(e, kind=kind, person=data["person"]) for e in data["events"]]
        out.sort(key=lambda e: e["at"])   # stable: same-time events keep file order
        return out

    def _append(self, kind, bid, new_events):
        path = self._event_path(kind, bid, self.me)
        data = _read_json(path) if path.exists() else {"batch": bid, "person": self.me, "events": []}
        data["events"] += new_events
        _write_json(path, data)

    # state

    def summary(self, batch: dict) -> dict:
        """{"status": ..., "changes": {key: {"state", "value", "by", "at", "note", "revision"}},
        "counts": {state: n}, "requests": [batch-level notes for this revision]}.

        A change is pending, approved (value is what to write, which may be
        a reviewer's edit), rejected, sent_back, conflict, or applied. A
        reviewer who clears their decision puts it back to pending; "by" then
        says who cleared it. "revision" is the submission a review decision
        was made on (None for apply events and undecided changes), so a
        decision carried over from before a resubmission can be told apart.

        The batch is draft or withdrawn (as its author set it), or, once
        submitted: submitted (nothing decided), in_review, changes_requested,
        approved (everything decided, something still to write), applied, or
        rejected (everything rejected).
        """
        chs = {c["key"]: c for c in changes(batch)}
        states = {k: {"state": "pending", "value": c["to"], "by": None, "at": None, "note": "",
                      "revision": None} for k, c in chs.items()}
        requests = []
        for e in self.events(batch["id"]):
            if e["kind"] == "reviews" and e["decision"] == "request_changes":
                if e["revision"] == batch["revision"]:
                    requests.append({"by": e["person"], "at": e["at"], "note": e["note"]})
                continue
            c = chs.get(e["key"])
            if c is None:          # the labeler has since dropped this change
                continue
            if e["kind"] == "reviews":
                if e["reviewed"] != {"from": c["from"], "to": c["to"]}:
                    continue       # decided on a value the labeler has since changed
                if e["decision"] == "send_back" and e["revision"] != batch["revision"]:
                    continue       # sent back, and the batch has been resubmitted since
                state = _DECISION_STATE[e["decision"]]
                value = e["value"] if e["decision"] == "edit" else c["to"]
            else:
                state = _APPLY_STATE[e["result"]]
                value = states[c["key"]]["value"]
            states[c["key"]] = {"state": state, "value": value, "by": e["person"], "at": e["at"],
                                "note": e.get("note", ""), "revision": e.get("revision")}
            if e["kind"] == "applied" and e["result"] == "error":
                states[c["key"]]["error"] = True

        counts = {}
        for s in states.values():
            counts[s["state"]] = counts.get(s["state"], 0) + 1
        return {"status": self._status(batch, counts, requests), "changes": states,
                "counts": counts, "requests": requests}

    @staticmethod
    def _status(batch, counts, requests):
        if batch["status"] in ("draft", "withdrawn"):
            return batch["status"]
        if requests or counts.get("sent_back"):
            return "changes_requested"
        if counts and set(counts) == {"pending"}:
            return "submitted"
        if counts.get("pending") or counts.get("conflict"):
            return "in_review"
        if counts.get("approved"):
            return "approved"
        if counts.get("applied"):
            return "applied"
        return "rejected"

    def status(self, bid: str) -> str:
        return self.summary(self.batch(bid))["status"]

    def pending_index(self) -> dict:
        """Changes not yet written or rejected, across all batches (drafts
        included), by what they change: {change key: [{"batch", "author",
        "to", "state", "batch_status"}]}. The label page uses it to mark
        photos someone else has suggested changes for; review uses it to warn
        about two batches changing the same field."""
        index = {}
        for b in self.batches():
            if b["status"] == "withdrawn":
                continue
            s = self.summary(b)
            for c in changes(b):
                st = s["changes"][c["key"]]["state"]
                if st in ("applied", "rejected"):
                    continue
                index.setdefault(c["key"], []).append({
                    "batch": b["id"], "author": b["author"], "to": c["to"],
                    "state": st, "batch_status": s["status"]})
        return index

    # labeling: only a batch's author, with the label role

    def create_batch(self, label: str = "") -> dict:
        self._require("label")
        day = self.clock().astimezone(dt.timezone.utc).strftime("%Y%m%d")
        n = 1
        while self._batch_path(f"{self.me}-{day}-{n}").exists():
            n += 1
        now = self._now()
        batch = {"id": f"{self.me}-{day}-{n}", "author": self.me, "label": label.strip(),
                 "status": "draft", "revision": 0, "created_at": now, "updated_at": now,
                 "submitted_at": None, "photos": {}, "albums": {}, "notes": {}}
        _write_json(self._batch_path(batch["id"]), batch)
        return batch

    def my_drafts(self) -> list[dict]:
        """This person's drafts, least recently changed first."""
        mine = [b for b in self.batches() if b["author"] == self.me and b["status"] == "draft"]
        return sorted(mine, key=lambda b: (b["updated_at"], b["created_at"], len(b["id"]), b["id"]))

    def current_draft(self) -> dict | None:
        """The draft new edits go into: whichever of this person's drafts
        changed most recently. Reopening a batch, continuing one, or starting
        a new one each changes it, so each makes it current. Nothing extra is
        stored."""
        drafts = self.my_drafts()
        return drafts[-1] if drafts else None

    def continue_editing(self, bid: str) -> dict:
        """Make one of this person's drafts the one new edits go into."""
        batch = self._own_draft(bid)
        return self._save(batch)

    def _own(self, bid):
        self._require("label")
        batch = self.batch(bid)
        if batch["author"] != self.me:
            raise NotAllowed(f"only {batch['author']} can change batch {bid}")
        return batch

    def _own_draft(self, bid):
        batch = self._own(bid)
        if batch["status"] != "draft":
            raise NotAllowed(f"batch {bid} is {batch['status']}: reopen it to make changes")
        return batch

    def _save(self, batch):
        batch["updated_at"] = self._now()
        _write_json(self._batch_path(batch["id"]), batch)
        return batch

    def _refuse_if_applied(self, batch, key):
        if self.summary(batch)["changes"].get(key, {}).get("state") == "applied":
            raise NotAllowed(f"{key} has already been written to Flickr")

    def set_change(self, bid: str, target: str, tid: str, field: str, from_, to) -> dict:
        """Suggest a new value for one field. `from_` is the value the labeler
        sees now (the tool's form of Flickr's value). Setting a field back to
        that value drops the change."""
        if field in F.TAG_FIELDS:
            raise F.InvalidValue("use add_tag or remove_tag for tags")
        batch = self._own_draft(bid)
        to = F.check_value(target, field, to)
        tid = str(tid)
        self._refuse_if_applied(batch, F.change_key(target, tid, field))
        group = batch[_GROUP[target]]
        entry = group.setdefault(tid, {})
        if field in entry:
            from_ = entry[field]["from"]   # keep what the labeler saw first
        if to == from_:
            entry.pop(field, None)
        else:
            entry[field] = {"from": from_, "to": to}
        if not entry:
            del group[tid]
        return self._save(batch)

    def add_tag(self, bid: str, tid: str, tag: str) -> dict:
        """Suggest adding a tag to a photo (cancels a suggestion to remove it)."""
        return self._tag(bid, str(tid), F.check_tag(tag), "tags_add", "tags_remove")

    def remove_tag(self, bid: str, tid: str, tag: str) -> dict:
        """Suggest removing a tag from a photo (cancels a suggestion to add it)."""
        if not F.normalize_tag(tag):
            raise F.InvalidValue("no such tag")
        return self._tag(bid, str(tid), F.normalize_tag(tag), "tags_remove", "tags_add")

    def _tag(self, bid, tid, tag, field, opposite):
        batch = self._own_draft(bid)
        norm = F.normalize_tag(tag)
        entry = batch["photos"].setdefault(tid, {})
        others = [t for t in entry.get(opposite, []) if F.normalize_tag(t) != norm]
        if len(others) != len(entry.get(opposite, [])):
            self._refuse_if_applied(batch, F.change_key(F.PHOTO, tid, opposite, norm))
            entry[opposite] = others
        elif norm not in map(F.normalize_tag, entry.get(field, [])):
            entry.setdefault(field, []).append(tag)
        for f in (field, opposite):
            if f in entry and not entry[f]:
                del entry[f]
        if not entry:
            del batch["photos"][tid]
        return self._save(batch)

    def drop_change(self, bid: str, key: str) -> dict:
        """Take a change out of a batch."""
        batch = self._own_draft(bid)
        self._refuse_if_applied(batch, key)
        target, tid, field, tag = F.parse_key(key)
        group = batch[_GROUP[target]]
        entry = group.get(tid, {})
        if tag is None:
            entry.pop(field, None)
        elif field in entry:
            entry[field] = [t for t in entry[field] if F.normalize_tag(t) != tag]
            if not entry[field]:
                del entry[field]
        if tid in group and not entry:
            del group[tid]
        return self._save(batch)

    def set_note(self, bid: str, target: str, tid: str, text: str) -> dict:
        """A note to reviewers about one photo or album ("Suggest grouping
        'construction' under Program?"). Empty text removes it."""
        batch = self._own(bid)
        key = f"{target}/{tid}"
        if text.strip():
            batch["notes"][key] = text.strip()
        else:
            batch["notes"].pop(key, None)
        return self._save(batch)

    def set_label(self, bid: str, label: str) -> dict:
        batch = self._own(bid)
        batch["label"] = label.strip()
        return self._save(batch)

    def submit(self, bid: str) -> dict:
        batch = self._own_draft(bid)
        if not changes(batch):
            raise NotAllowed("there's nothing in this batch to submit")
        batch.update(status="submitted", revision=batch["revision"] + 1, submitted_at=self._now())
        return self._save(batch)

    def reopen(self, bid: str) -> dict:
        """Back to draft, to make changes. Decisions already made still count
        for every change the labeler leaves as it is."""
        batch = self._own(bid)
        batch["status"] = "draft"
        return self._save(batch)

    def withdraw(self, bid: str) -> dict:
        batch = self._own(bid)
        batch["status"] = "withdrawn"
        return self._save(batch)

    # reviewing: the review role (the apply role may also send things back)

    def _reviewable(self, bid):
        batch = self.batch(bid)
        if batch["status"] != "submitted":
            raise NotAllowed(f"batch {bid} is {batch['status']}, not submitted")
        return batch

    def decide(self, bid: str, key: str, decision: str, value=None, note: str = "") -> None:
        """Approve, edit (approve with the reviewer's value), reject, send
        back (with a note), or clear (back to undecided) one change."""
        self.decide_many(bid, {key: (decision, value, note)})

    def decide_many(self, bid: str, decisions: dict) -> None:
        """{key: (decision, value, note)}, all written at once."""
        if any(d == "send_back" for d, _, _ in decisions.values()):
            self._require("review", "apply")
        if any(d != "send_back" for d, _, _ in decisions.values()):
            self._require("review")
        batch = self._reviewable(bid)
        chs = {c["key"]: c for c in changes(batch)}
        states = self.summary(batch)["changes"]
        now, events = self._now(), []
        for key, (decision, value, note) in decisions.items():
            if decision not in DECISIONS:
                raise ValueError(f"decision must be one of {', '.join(DECISIONS)}")
            if key not in chs:
                raise LookupError(f"batch {bid} has no change {key}")
            if states[key]["state"] == "applied":
                raise NotAllowed(f"{key} has already been written to Flickr")
            c = chs[key]
            event = {"at": now, "key": key, "decision": decision, "note": (note or "").strip(),
                     "reviewed": {"from": c["from"], "to": c["to"]}, "revision": batch["revision"]}
            if decision == "edit":
                if c["field"] in F.TAG_FIELDS:
                    raise F.InvalidValue("a tag can be approved or rejected, not edited")
                event["value"] = F.check_value(c["target"], c["field"], value)
            elif value is not None:
                raise ValueError("only an edit takes a value")
            if decision == "send_back" and not event["note"]:
                raise F.InvalidValue("say why when sending something back")
            events.append(event)
        self._append("reviews", bid, events)

    def accept_remaining(self, bid: str, target: str | None = None, tid: str | None = None) -> int:
        """Approve every change still waiting for a decision (pending or
        conflict), in the whole batch or for one photo or album. Changes
        already decided keep their decision. Returns how many were approved."""
        return self._decide_remaining(bid, "approve", target, tid)

    def reject_remaining(self, bid: str, target: str | None = None, tid: str | None = None) -> int:
        """Reject every change still waiting for a decision, like
        accept_remaining: approvals already made stand."""
        return self._decide_remaining(bid, "reject", target, tid)

    def _decide_remaining(self, bid, decision, target, tid):
        self._require("review")
        batch = self._reviewable(bid)
        states = self.summary(batch)["changes"]
        keys = [c["key"] for c in changes(batch)
                if states[c["key"]]["state"] in _UNDECIDED
                and (target is None or (c["target"] == target and c["id"] == str(tid)))]
        if keys:
            self.decide_many(bid, {k: (decision, None, "") for k in keys})
        return len(keys)

    def request_changes(self, bid: str, note: str) -> None:
        """Send the whole batch back to its author with a note."""
        self._require("review", "apply")
        batch = self._reviewable(bid)
        if not note.strip():
            raise F.InvalidValue("say what should change")
        self._append("reviews", bid, [{"at": self._now(), "key": None, "decision": "request_changes",
                                       "note": note.strip(), "revision": batch["revision"]}])

    # applying: the apply role

    def record_apply(self, bid: str, results: dict) -> None:
        """Record what happened when writing approved changes to Flickr:
        {key: {"result": "applied" | "conflict" | "error", "old": <value on
        Flickr before>, "new": <value written>, "note": ...}}."""
        self._require("apply")
        batch = self._reviewable(bid)
        states = self.summary(batch)["changes"]
        now, events = self._now(), []
        for key, r in results.items():
            if key not in states:
                raise LookupError(f"batch {bid} has no change {key}")
            if states[key]["state"] != "approved":
                raise NotAllowed(f"{key} is {states[key]['state']}, not approved")
            if r.get("result") not in APPLY_RESULTS:
                raise ValueError(f"result must be one of {', '.join(APPLY_RESULTS)}")
            events.append({"at": now, "key": key, "result": r["result"], "old": r.get("old"),
                           "new": r.get("new"), "note": r.get("note", "")})
        self._append("applied", bid, events)

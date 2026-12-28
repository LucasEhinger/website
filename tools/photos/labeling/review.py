"""What the Review and Tags pages show, built from the store and Flickr.

Review shows each change in a batch three ways: what's on Flickr now, what
the labeler saw when they wrote the suggestion (`from`), and what they
propose (`to`). If the first two differ, the photo changed on Flickr since;
the change is flagged. It's also flagged when another open batch (drafts
included) changes the same field.

Tag housekeeping lists what needs a hand edit to _data/photos.yml: tags in
no group, multi-word tags with no display name, and "other" history notes
that recur.

Nothing here writes anything; the routes in labeler.py do that through the
store.
"""

from __future__ import annotations

from . import fields as F
from .store import changes as batch_changes

# Batches the review queue lists. Drafts, withdrawn, rejected, approved and
# applied batches aren't waiting for a reviewer.
QUEUE_STATUSES = ("submitted", "in_review", "changes_requested")


def flickr_value(photo: dict, field: str):
    """A photo's value for one field on Flickr, in the tool's form."""
    if field in F.HISTORY or field == "item":
        return photo["history"].get(field)
    return photo[field]


def photo_index(reader, refresh: bool = False) -> dict:
    """{photo id: (album, photo, position)} across every album, in the club's
    album order. A photo in several albums is listed under the first."""
    index = {}
    for a in reader.albums(refresh):
        for p in reader.album_photos(a):
            if p["id"] not in index:
                index[p["id"]] = (a, p, len(index))
    return index


# ----------------------------------------------------------------- the queue

def _albums_of(batch: dict, index: dict, albums: dict) -> list[str]:
    """Titles of the albums a batch touches, in the club's order."""
    found = {}
    for aid in batch["albums"]:
        if aid in albums:
            found[aid] = albums[aid]
    for pid in batch["photos"]:
        if pid in index:
            a = index[pid][0]
            found[a["id"]] = a
    order = list(albums)
    return [a["title"] or "Untitled album" for a in sorted(found.values(), key=lambda a: order.index(a["id"]))]


def batch_info(store, batch: dict, summary: dict) -> dict:
    return {
        "id": batch["id"], "label": batch["label"], "author": batch["author"],
        "mine": batch["author"] == store.me, "status": summary["status"],
        "revision": batch["revision"], "submitted_at": batch["submitted_at"],
        "updated_at": batch["updated_at"], "count": len(summary["changes"]),
        "counts": summary["counts"], "requests": summary["requests"],
        # Decisions can be made only while the author has it submitted.
        "open": batch["status"] == "submitted",
    }


def queue(reader, store) -> list[dict]:
    """Batches waiting for a reviewer, most recently submitted first."""
    index = photo_index(reader)
    albums = {a["id"]: a for a in reader.albums()}
    out = []
    for b in store.batches():
        s = store.summary(b)
        if s["status"] in QUEUE_STATUSES:
            out.append(dict(batch_info(store, b, s), albums=_albums_of(b, index, albums)))
    out.sort(key=lambda b: (b["submitted_at"] or "", b["id"]), reverse=True)
    return out


# ---------------------------------------------------------------- one batch

def _now(c: dict, photo: dict | None, album: dict | None):
    """What Flickr has now for one change, in the same form as its `from`:
    for a tag, the tag if the photo has it, else None."""
    if c["target"] == F.ALBUM:
        return album[c["field"]] if album else None
    if photo is None:
        return None
    if c["field"] in F.TAG_FIELDS:
        has = c["tag"] in {F.normalize_tag(t) for t in photo["tags"]}
        return c["tag"] if has else None
    return flickr_value(photo, c["field"])


def _changed_since(c: dict, now) -> bool:
    if c["field"] in F.TAG_FIELDS:
        return (now is None) != (c["from"] is None)
    return now != c["from"]


def batch_detail(reader, store, bid: str, refresh: bool = False) -> dict:
    """Everything the review page shows for one batch: the batch, then one
    item per album or photo it changes (albums first, then photos in album
    order), each with its changes."""
    batch = store.batch(bid)                       # a LookupError (404) before reading Flickr
    index = photo_index(reader, refresh)
    albums = {a["id"]: a for a in reader.albums()}
    album_order = list(albums)
    summary = store.summary(batch)
    pending = store.pending_index()

    items = {}
    for c in batch_changes(batch):
        target, tid = c["target"], c["id"]
        item = items.get((target, tid))
        if item is None:
            item = items[(target, tid)] = _item(target, tid, batch, index, albums)
        photo = index[tid][1] if target == F.PHOTO and tid in index else None
        album = albums.get(tid) if target == F.ALBUM else None
        now = _now(c, photo, album)
        st = summary["changes"][c["key"]]
        item["changes"].append({
            "key": c["key"], "field": c["field"], "tag": c["tag"],
            "from": c["from"], "to": c["to"], "now": now,
            "flickr_changed": item["found"] and _changed_since(c, now),
            "state": st["state"], "value": st["value"], "by": st["by"], "at": st["at"],
            "note": st["note"], "error": st.get("error", False),
            "earlier": st["revision"] is not None and st["revision"] < batch["revision"],
            "others": [e for e in pending.get(c["key"], []) if e["batch"] != bid],
        })

    def order(item):
        if item["target"] == F.ALBUM:
            return (0, album_order.index(item["id"]) if item["found"] else len(album_order), item["id"])
        return (1, index[item["id"]][2] if item["found"] else len(index), item["id"])

    return {"batch": batch_info(store, batch, summary),
            "items": sorted(items.values(), key=order),
            "fetched_at": reader.fetched_at()}


def _item(target, tid, batch, index, albums):
    note = batch["notes"].get(f"{target}/{tid}", "")
    if target == F.ALBUM:
        a = albums.get(tid)
        return {"target": target, "id": tid, "found": a is not None, "note": note, "changes": [],
                "title": a["title"] if a else "", "thumb": a["cover"] if a else None,
                "flickr_url": a["flickr_url"] if a else None, "album": None}
    if tid not in index:
        return {"target": target, "id": tid, "found": False, "note": note, "changes": [],
                "title": "", "thumb": None, "large": None, "flickr_url": None, "album": None}
    a, p, _ = index[tid]
    return {"target": target, "id": tid, "found": True, "note": note, "changes": [],
            "title": p["title"], "thumb": p["thumb"], "large": p["large"],
            "flickr_url": p["flickr_url"], "date_taken": p["date_taken"],
            "album": {"id": a["id"], "title": a["title"]}}


# ------------------------------------------------------------ tag housekeeping

def _note_key(note: str) -> str:
    return " ".join(note.lower().split()).rstrip(".")


def housekeeping(reader, store) -> dict:
    """What needs a hand edit to _data/photos.yml:

    - "ungrouped": tags in no group, so the photo page puts them under "More";
    - "unlabeled": tags typed as more than one word ("ice climbing") with no
      display name in tag_labels, so the page would show "iceclimbing";
    - "other_notes": "other" history notes on two or more photos, which may
      deserve a proper choice.

    Each counts photos on Flickr ("on_flickr") and photos with the change
    suggested in an open batch ("pending"). Flickr's listings keep only the
    squashed form of a tag, so a tag counts as multi-word only when the tool
    has seen it typed with a space, in a batch.
    """
    site = reader.site
    grouped = {t for g in site["tag_groups"] for t in g["tags"]}
    labels = site["tag_labels"]
    hidden = {site["highlights_tag"]} - {""}

    def shown(t):
        """Tags the photo page shows as buttons (not years, not the highlight tag)."""
        return t and t not in hidden and not (t.isdigit() and len(t) == 4)

    on_flickr, pending, typed = {}, {}, {}
    notes = {}     # (field, note key) -> {"field", "note", "on_flickr", "pending"}

    def note_entry(field, note):
        return notes.setdefault((field, _note_key(note)), {
            "field": field, "label": F.HISTORY[field]["label"], "note": note, "on_flickr": 0, "pending": 0})

    for _, p, _ in photo_index(reader).values():
        for t in {F.normalize_tag(t) for t in p["tags"]}:
            on_flickr[t] = on_flickr.get(t, 0) + 1
        for field in F.HISTORY:
            v = p["history"].get(field)
            if v and v["choice"] == "other" and v["note"]:
                note_entry(field, v["note"])["on_flickr"] += 1

    for b in store.batches():
        if b["status"] == "withdrawn":
            continue
        for c in batch_changes(b):
            if c["field"] == "tags_add" and " " in c["to"].strip():
                typed.setdefault(c["tag"], " ".join(c["to"].split()))

    for key, entries in store.pending_index().items():
        target, tid, field, tag = F.parse_key(key)
        if field == "tags_add":
            pending[tag] = pending.get(tag, 0) + 1
        elif field in F.HISTORY:
            seen = set()
            for e in entries:
                v = e["to"]
                if v and v["choice"] == "other" and v["note"] and _note_key(v["note"]) not in seen:
                    seen.add(_note_key(v["note"]))
                    note_entry(field, v["note"])["pending"] += 1

    def row(t):
        return {"tag": t, "label": labels.get(t), "typed": typed.get(t),
                "on_flickr": on_flickr.get(t, 0), "pending": pending.get(t, 0)}

    tags = sorted(t for t in set(on_flickr) | set(pending) if shown(t))
    by_use = lambda r: (-(r["on_flickr"] + r["pending"]), r["tag"])   # noqa: E731
    return {
        "ungrouped": sorted((row(t) for t in tags if t not in grouped), key=by_use),
        "unlabeled": sorted((row(t) for t in tags if t not in labels and t in typed), key=by_use),
        "other_notes": sorted((n for n in notes.values() if n["on_flickr"] + n["pending"] >= 2),
                              key=lambda n: (-(n["on_flickr"] + n["pending"]), n["field"], n["note"].lower())),
        "groups": [g["name"] for g in site["tag_groups"]],
    }

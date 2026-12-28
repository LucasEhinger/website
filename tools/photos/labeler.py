"""The photo labeling tool: a small web app that runs on your own computer.

    pip install -r tools/photos/requirements.txt     # once
    cp tools/photos/local.example.yml tools/photos/local.yml   # once; set `me`
    python3 tools/photos/labeler.py                  # then open http://localhost:5055

It only listens on this computer (127.0.0.1), not on the network. See
labeling-tool-notes.md for what it does and how.
"""

from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR))

from labeling import fields as F                       # noqa: E402
from labeling import gitnote                           # noqa: E402
from labeling.flickr import MISSING, COUNTED, FlickrError, Reader, load_site   # noqa: E402
from labeling.store import NotAllowed, changes as batch_changes, open_store   # noqa: E402

DEFAULT_PORT = 5055   # not 5000: macOS uses that for AirPlay


def create_app(reader: Reader, store) -> Flask:
    app = Flask(__name__, static_folder=str(TOOL_DIR / "static"), static_url_path="/static")
    app.json.sort_keys = False

    def refresh() -> bool:
        return request.args.get("refresh") in ("1", "true")

    @app.get("/")
    def index():
        return send_from_directory(TOOL_DIR / "static", "index.html")

    @app.get("/api/session")
    def session():
        person = store.people[store.me]
        return jsonify(me=store.me, name=person["name"], roles=person["roles"])

    @app.get("/api/config")
    def config():
        site = reader.site
        return jsonify(
            tag_groups=site["tag_groups"],
            tag_labels=site["tag_labels"],
            hidden_tags=[site["highlights_tag"]] if site["highlights_tag"] else [],
            history=F.HISTORY,
            granularity=F.GRANULARITY,
            credit_types=F.CREDIT_TYPES,
            missing=MISSING,
            counted=COUNTED,
        )

    @app.get("/api/albums")
    def albums():
        data = reader.albums(refresh())
        return jsonify(albums=data, fetched_at=reader.fetched_at())

    @app.get("/api/albums/<album_id>")
    def album(album_id):
        try:
            return jsonify(reader.album(album_id, refresh()))
        except LookupError as e:
            return jsonify(error=str(e)), 404

    # ------------------------------------------------------------ labeling
    #
    # Everything below changes the person's own batches through the store,
    # which checks roles. `from` (the value a suggestion starts from) is
    # always read here from Flickr's cache, never taken from the page, so a
    # stale tab can't record a wrong starting value. Writes run one at a
    # time: Flask serves requests in parallel, and two saves of the same batch
    # file would otherwise overwrite each other.

    lock = threading.RLock()

    def body() -> dict:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise F.InvalidValue("expected a JSON object")
        return data

    def ids_of(data) -> list[str]:
        ids = data.get("ids") if data.get("ids") is not None else [data.get("id")]
        if not isinstance(ids, list) or not ids or any(i in (None, "") for i in ids):
            raise F.InvalidValue("say which photos")
        return [str(i) for i in ids]

    def photo_of(album_id, photo_id) -> dict:
        for p in reader.album(str(album_id))["photos"]:
            if p["id"] == photo_id:
                return p
        raise LookupError(f"no photo {photo_id} in album {album_id}")

    def flickr_of(p, field):
        """A photo's value for one field on Flickr, in the tool's form."""
        return p["history"].get(field) if field in F.HISTORY or field == "item" else p[field]

    def value_now(target, album_id, tid, field):
        """What Flickr has now for one field, in the tool's form."""
        if target == F.ALBUM:
            return reader.album(tid)["album"][field]
        return flickr_of(photo_of(album_id, tid), field)

    def draft_id(album_id) -> str:
        """The draft edits go into; the first edit starts one named after the album."""
        draft = store.current_draft()
        if draft:
            return draft["id"]
        return store.create_batch(reader.album(str(album_id))["album"]["title"] or "Untitled album")["id"]

    def label_state() -> dict:
        """Everything the page needs to show this person's suggestions: their
        batches (newest first), the batch edits go into, each change in their
        open batches, their notes, and other people's open changes by key."""
        mine = sorted((b for b in store.batches() if b["author"] == store.me),
                      key=lambda b: (b["updated_at"], b["id"]), reverse=True)
        current = store.current_draft()
        out_batches, out_changes = [], []
        for b in mine:
            s = store.summary(b)
            chs = batch_changes(b)
            out_batches.append({
                "id": b["id"], "label": b["label"], "status": s["status"], "revision": b["revision"],
                "updated_at": b["updated_at"], "submitted_at": b["submitted_at"],
                "count": len(chs), "counts": s["counts"], "requests": s["requests"]})
            if b["status"] == "withdrawn":
                continue
            for c in chs:
                st = s["changes"][c["key"]]
                if st["state"] != "applied":
                    out_changes.append(dict(c, batch=b["id"], batch_status=s["status"], state=st["state"],
                                            note=st["note"], by=st["by"]))
        others = {k: [e for e in v if e["author"] != store.me] for k, v in store.pending_index().items()}
        return {"current": current["id"] if current else None,
                "batches": out_batches, "changes": out_changes,
                "notes": current["notes"] if current else {},
                "others": {k: v for k, v in others.items() if v}}

    def reply():
        return jsonify(label=label_state())

    @app.get("/api/label-state")
    def get_label_state():
        return jsonify(label=label_state())

    @app.post("/api/changes")
    def set_change():
        """Suggest a value for one field of one or more photos, or an album:
        {"target": "photo", "album": id, "id" or "ids": ..., "field": ..., "to": ...}."""
        data = body()
        target, field = data.get("target"), data.get("field")
        F.check_field(target, field)
        if "to" not in data:
            raise F.InvalidValue("no new value")
        to = F.check_value(target, field, data["to"])   # before a draft is started for it
        ids = ids_of(data)
        with lock:
            bid = draft_id(data.get("album") or ids[0])
            for tid in ids:
                store.set_change(bid, target, tid, field, value_now(target, data.get("album"), tid, field), to)
            return reply()

    @app.post("/api/tags")
    def change_tags():
        """{"album": id, "id" or "ids": ..., "tag": "ice climbing", "action": "add" | "remove"}."""
        data = body()
        action = data.get("action")
        if action not in ("add", "remove"):
            raise F.InvalidValue('action must be "add" or "remove"')
        tag = F.check_tag(data.get("tag"))
        norm = F.normalize_tag(tag)
        ids = ids_of(data)
        with lock:
            draft = store.current_draft()
            apply_to, why = [], ""
            for tid in ids:
                has = norm in {F.normalize_tag(t) for t in photo_of(data.get("album"), tid)["tags"]}
                entry = draft["photos"].get(tid, {}) if draft else {}
                queued = lambda f: norm in {F.normalize_tag(t) for t in entry.get(f, [])}   # noqa: E731
                if action == "add" and has and not queued("tags_remove"):
                    why = f"already has the tag {tag}"       # nothing to add
                elif action == "remove" and not has and not queued("tags_add"):
                    why = f"doesn't have the tag {tag}"      # nothing to remove
                else:
                    apply_to.append(tid)
            if not apply_to:   # with several photos, those that don't need it are simply skipped
                raise F.InvalidValue(f"this photo {why}" if len(ids) == 1
                                     else f"none of the selected photos need this change ({why})")
            bid = draft_id(data.get("album"))
            for tid in apply_to:
                (store.add_tag if action == "add" else store.remove_tag)(bid, tid, tag)
            return reply()

    @app.delete("/api/changes")
    def undo_change():
        """Take changes out of a draft: ?key=photo/54123/title[&key=...][&batch=id]."""
        keys = request.args.getlist("key")
        if not keys:
            raise F.InvalidValue("say which change")
        for key in keys:
            F.parse_key(key)
        bid = request.args.get("batch") or (store.current_draft() or {}).get("id")
        if not bid:
            raise LookupError("no draft to take the change out of")
        with lock:
            for key in keys:
                store.drop_change(bid, key)
            return reply()

    @app.post("/api/notes")
    def set_note():
        """A note to reviewers about one photo or album: {"target", "id", "text", "album"}."""
        data = body()
        if data.get("target") not in F.TARGETS:
            raise F.InvalidValue("note on a photo or an album")
        text = data.get("text") or ""
        with lock:
            draft = store.current_draft()
            if not draft and not text.strip():
                return reply()
            store.set_note(draft["id"] if draft else draft_id(data.get("album") or data.get("id")),
                           data["target"], str(data.get("id")), text)
            return reply()

    @app.post("/api/batches")
    def new_batch():
        """Start a new batch; it becomes the one edits go into."""
        with lock:
            store.create_batch(str(body().get("label") or ""))
            return reply()

    @app.post("/api/batches/<bid>/<action>")
    def batch_action(bid, action):
        """submit, reopen, withdraw, continue (make it the batch edits go into) or rename."""
        with lock:
            if action == "submit":
                store.submit(bid)
            elif action == "reopen":
                if store.status(bid) == "applied":
                    raise NotAllowed("this batch has already been written to Flickr")
                store.reopen(bid)
            elif action == "withdraw":
                store.withdraw(bid)
            elif action == "continue":
                store.continue_editing(bid)
            elif action == "rename":
                store.set_label(bid, str(body().get("label") or ""))
            else:
                return jsonify(error=f"no action {action}"), 404
            return reply()

    @app.get("/api/suggestions")
    def suggestions():
        """Tags and credit names already in use, for the edit panel's suggestions."""
        counts, names = {}, set()
        hidden = {reader.site["highlights_tag"]} - {""}
        for a in reader.albums():
            if a["credit"]:
                names.add(a["credit"]["name"])
            for p in reader.album_photos(a):
                if p["credit"]:
                    names.add(p["credit"]["name"])
                for t in p["tags"]:
                    n = F.normalize_tag(t)
                    if n and n not in hidden and not (n.isdigit() and len(n) == 4):
                        counts[n] = counts.get(n, 0) + 1
        for b in store.batches():
            if b["status"] == "withdrawn":
                continue
            for c in batch_changes(b):
                if c["field"] == "tags_add":
                    n = F.normalize_tag(c["to"])
                    counts[n] = counts.get(n, 0)   # a tag only in drafts is still worth suggesting
                elif c["field"] == "credit" and c["to"]:
                    names.add(c["to"]["name"])
        labels = reader.site["tag_labels"]
        tags = [{"tag": t, "label": labels.get(t, t), "count": n}
                for t, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        return jsonify(tags=tags, credits=sorted(names, key=str.lower))

    APPLY_FIELDS = ("credit", "acquired", "original", "digitized", "item")

    @app.post("/api/apply-to-album")
    def apply_to_album():
        """Put a credit and/or history on every photo in an album, as
        ordinary photo changes in the current draft. A photo that already has
        a value for a field (on Flickr, or in this draft) keeps it unless
        "overwrite" is set. {"album": id, "fields": {"credit": ..., "digitized":
        ...}, "overwrite": false}. Replies with how many photos each field
        was set on, kept its own value, or already had this value."""
        data = body()
        fields = data.get("fields")
        if not isinstance(fields, dict) or not fields:
            raise F.InvalidValue("choose something to apply")
        if set(fields) - set(APPLY_FIELDS):
            raise F.InvalidValue(f"only {', '.join(APPLY_FIELDS)} can be applied to a whole album")
        values = {f: F.check_value(F.PHOTO, f, v) for f, v in fields.items()}
        overwrite = bool(data.get("overwrite"))
        with lock:
            found = reader.album(str(data.get("album") or ""))
            photos = found["photos"]
            if not photos:
                raise F.InvalidValue("this album has no photos")
            bid = draft_id(found["album"]["id"])
            entries = store.batch(bid)["photos"]
            result = {f: {"set": 0, "kept": 0, "same": 0} for f in values}
            for p in photos:
                for f, to in values.items():
                    queued = entries.get(p["id"], {}).get(f)
                    now = queued["to"] if queued else flickr_of(p, f)
                    if now == to:
                        result[f]["same"] += 1
                    elif now not in (None, "") and not overwrite:
                        result[f]["kept"] += 1
                    else:
                        try:
                            store.set_change(bid, F.PHOTO, p["id"], f, flickr_of(p, f), to)
                            result[f]["set"] += 1
                        except NotAllowed:        # already written to Flickr
                            result[f]["kept"] += 1
            return jsonify(label=label_state(), applied=result, photos=len(photos))

    @app.get("/api/git-status")
    def git_status():
        """Label files not yet committed or pushed (read-only)."""
        return jsonify(gitnote.status(store.dir))

    @app.errorhandler(F.InvalidValue)
    def invalid(e):
        return jsonify(error=str(e)), 400

    @app.errorhandler(ValueError)
    def bad_request(e):
        return jsonify(error=str(e)), 400

    @app.errorhandler(NotAllowed)
    def not_allowed(e):
        return jsonify(error=str(e)), 403

    @app.errorhandler(LookupError)
    def not_found(e):
        return jsonify(error=str(e.args[0] if e.args else "not found")), 404

    @app.errorhandler(FlickrError)
    def flickr_error(e):
        return jsonify(error=str(e)), 502

    return app


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the photo labeling tool.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--labels-dir", help="keep labels here instead of tools/photos/labels (for trying things out)")
    parser.add_argument("--me", help="act as this person instead of the one in local.yml (for trying things out)")
    args = parser.parse_args(argv)
    try:
        store = open_store(TOOL_DIR, args.labels_dir, args.me)
    except (FileNotFoundError, ValueError) as e:
        sys.exit(f"Can't start: {e}")
    reader = Reader(load_site(), TOOL_DIR / ".cache")
    print(f"Photo labeling tool for {store.me}: http://localhost:{args.port}  (Ctrl-C to stop)")
    create_app(reader, store).run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()

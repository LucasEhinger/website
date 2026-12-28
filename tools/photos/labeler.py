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
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR))

from labeling import fields as F                       # noqa: E402
from labeling.flickr import MISSING, COUNTED, FlickrError, Reader, load_site   # noqa: E402
from labeling.store import open_store                    # noqa: E402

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

    @app.errorhandler(FlickrError)
    def flickr_error(e):
        return jsonify(error=str(e)), 502

    return app


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the photo labeling tool.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    try:
        store = open_store(TOOL_DIR)
    except (FileNotFoundError, ValueError) as e:
        sys.exit(f"Can't start: {e}")
    reader = Reader(load_site(), TOOL_DIR / ".cache")
    print(f"Photo labeling tool for {store.me}: http://localhost:{args.port}  (Ctrl-C to stop)")
    create_app(reader, store).run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()

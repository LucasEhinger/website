"""Reading the club's albums and photos from Flickr.

Uses the same public, read-only API key as the photo page (_data/photos.yml),
and keeps what it reads in tools/photos/.cache/ so browsing doesn't run into
Flickr's limit of about 3,600 calls an hour.

Photos come back in the tool's form (see fields.py): the description split
from its credit, the date with its precision, ordinary tags apart from the
mitoc: machine tags that hold a photo's history, and a list of what's missing.

Flickr's album listing gives machine tags lowercased with spaces removed
("mitoc:item=slidebox3sleeve14"). Choices survive that, but a physical-item
location or an "other" note doesn't, so for photos that have one the reader
also asks for the photo's full info, which has the tags as they were typed.
That's cached by the photo's last-update time, so it's fetched again only when
the photo changes.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from . import fields as F

API = "https://api.flickr.com/services/rest/"
REPO_DIR = Path(__file__).resolve().parents[3]
PHOTO_EXTRAS = "description,tags,machine_tags,date_taken,last_update,url_q,url_z,url_b"
CACHE_HOURS = 1

# What a photo can be missing, in the order the tool lists them. Only the
# COUNTED ones make a photo "need info" (its red mark, and its album's count):
# a credit is often unknowable, and almost no photo has its history yet, so
# counting those would mark every photo. All of them can be filtered on.
MISSING = {
    "title": "Title",
    "date": "Date",
    "description": "Description",
    "credit": "Credit",
    "place": "Place",
    "history": "History",
}
COUNTED = ("title", "date", "description", "place")


class FlickrError(Exception):
    """Flickr couldn't be reached, or refused the request."""


# ------------------------------------------------------------------- settings

def load_site(repo_dir: Path = REPO_DIR) -> dict:
    """The photo page's settings from _data/photos.yml: the Flickr account,
    tag groups and tag display names."""
    data = yaml.safe_load((Path(repo_dir) / "_data" / "photos.yml").read_text(encoding="utf-8"))
    groups = [{"name": str(g["name"]), "tags": [F.normalize_tag(t) for t in g.get("tags") or []]}
              for g in data.get("tag_groups") or []]
    return {
        "api_key": data["flickr"]["api_key"],
        "user_id": data["flickr"]["user_id"],
        "tag_groups": groups,
        "tag_labels": {F.normalize_tag(k): v for k, v in (data.get("tag_labels") or {}).items()},
        "highlights_tag": F.normalize_tag(data.get("highlights_tag") or ""),
    }


def place_tags(site: dict) -> set[str]:
    return {t for g in site["tag_groups"] if g["name"].lower() == "place" for t in g["tags"]}


# ---------------------------------------------------------------------- calls

def http_fetch(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except OSError as e:
        raise FlickrError(f"couldn't reach Flickr ({e})") from e


# ----------------------------------------------------------------- conversion

def _words(s: str) -> str:
    return F.normalize_tag(s)


def album_from_flickr(s: dict, user_id: str) -> dict:
    body, credit = F.split_credit(F.plain_text(s["description"]["_content"]), F.ALBUM)
    title = s["title"]["_content"]
    missing = []
    if not title.strip() or title.strip().lower() == "unlabeled":
        missing.append("title")
    if not body:
        missing.append("description")
    return {
        "id": s["id"],
        "title": title,
        "description": body,
        "credit": credit,
        "count": int(s.get("photos") or s.get("count_photos") or 0),
        "cover": (s.get("primary_photo_extras") or {}).get("url_q"),
        "updated": int(s.get("date_update") or 0),
        "flickr_url": f"https://www.flickr.com/photos/{user_id}/albums/{s['id']}",
        "missing": missing,
    }


def _needs_info(machine_tags: list[str]) -> bool:
    """Whether a photo has history text that only its full info keeps intact."""
    return any(t.startswith(f"{F.MACHINE_NS}:item=") or
               (t.startswith(f"{F.MACHINE_NS}:") and "note=" in t) for t in machine_tags)


def photo_from_flickr(p: dict, album: dict, user_id: str, places: set[str],
                      raw_machine_tags: list[str] | None = None) -> dict:
    """A photo in the tool's form. `raw_machine_tags` are the photo's machine
    tags as typed, from its full info, when the reader fetched them."""
    title = "" if p.get("title") == "dummy name" else (p.get("title") or "")
    body, credit = F.split_credit(F.plain_text((p.get("description") or {}).get("_content", "")))
    machine = (p.get("machine_tags") or "").split()
    tags = [t for t in (p.get("tags") or "").split() if t not in machine and ":" not in t]
    history = F.history_from_tags(raw_machine_tags if raw_machine_tags is not None else machine)
    date = F.date_from_flickr(p.get("datetaken"), p.get("datetakengranularity"), p.get("datetakenunknown"))

    missing = []
    if not title or _words(title) == _words(album["title"]):
        missing.append("title")
    if not date:
        missing.append("date")
    # The photo page hides a description that only repeats the title.
    if not body or (title and _words(body) in _words(title)):
        missing.append("description")
    if not credit and not album.get("credit"):
        missing.append("credit")
    if not places & set(tags):
        missing.append("place")
    if not any(f in history for f in F.HISTORY):
        missing.append("history")

    return {
        "id": p["id"],
        "album": album["id"],
        "title": title,
        "description": body,
        "credit": credit,
        "credit_from_album": album.get("credit") if not credit else None,
        "date_taken": date,
        "tags": tags,
        "history": history,
        "thumb": p.get("url_q"),
        "medium": p.get("url_z") or p.get("url_q"),
        "large": p.get("url_b") or p.get("url_z") or p.get("url_q"),
        "flickr_url": f"https://www.flickr.com/photos/{user_id}/{p['id']}",
        "updated": int(p.get("lastupdate") or 0),
        "missing": missing,
    }


# --------------------------------------------------------------------- reader

class Reader:
    def __init__(self, site: dict, cache_dir: Path, fetch=http_fetch, clock=time.time,
                 max_age: float = CACHE_HOURS * 3600):
        self.site = site
        self.user = site["user_id"]
        self.places = place_tags(site)
        self.cache = Path(cache_dir)
        self.fetch = fetch
        self.clock = clock
        self.max_age = max_age

    def call(self, method: str, **params) -> dict:
        data = self.fetch(dict(method=method, api_key=self.site["api_key"], format="json",
                               nojsoncallback=1, **params))
        if data.get("stat") != "ok":
            raise FlickrError(f"Flickr said: {data.get('message', 'unknown error')} ({method})")
        return data

    # cache

    def _cached(self, name: str, build, refresh: bool = False, max_age: float | None = None):
        path = self.cache / name
        max_age = self.max_age if max_age is None else max_age
        if not refresh and path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if max_age < 0 or self.clock() - saved["fetched_at"] < max_age:
                return saved["data"]
        data = build()
        self.cache.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.cache, prefix=".tmp-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"fetched_at": self.clock(), "data": data}, f)
        os.replace(tmp, path)
        return data

    def fetched_at(self) -> float | None:
        """When the album list was last read from Flickr."""
        path = self.cache / "albums.json"
        return json.loads(path.read_text(encoding="utf-8"))["fetched_at"] if path.exists() else None

    # albums and photos

    def albums(self, refresh: bool = False) -> list[dict]:
        """Every album, in the club's order, each with "need_info" (how many
        of its photos are missing something in COUNTED) and the years its
        photos were taken ("first_year", "last_year"; None if none are dated).
        That means reading every album's photos (four at a time), which is
        cached like everything else."""
        def build():
            sets = self.call("flickr.photosets.getList", user_id=self.user, per_page=500,
                             primary_photo_extras="url_q")["photosets"]["photoset"]
            return [album_from_flickr(s, self.user) for s in sets]
        albums = self._cached("albums.json", build, refresh)
        with ThreadPoolExecutor(4) as pool:
            photo_lists = list(pool.map(lambda a: self.album_photos(a, refresh), albums))
        out = []
        for a, photos in zip(albums, photo_lists):
            need = sum(1 for p in photos if any(m in COUNTED for m in p["missing"]))
            years = sorted(int(p["date_taken"]["date"][:4]) for p in photos if p["date_taken"])
            out.append(dict(a, need_info=need, missing_counts=_count_missing(photos),
                            first_year=years[0] if years else None,
                            last_year=years[-1] if years else None))
        return out

    def album(self, album_id: str, refresh: bool = False) -> dict:
        """{"album": ..., "photos": [...]} for one album."""
        for a in self.albums():
            if a["id"] == album_id:
                photos = self.album_photos(a, refresh)
                return {"album": a, "photos": photos}
        raise LookupError(f"no album {album_id}")

    def album_photos(self, album: dict, refresh: bool = False) -> list[dict]:
        def build():
            raw, page = [], 1
            while True:
                r = self.call("flickr.photosets.getPhotos", photoset_id=album["id"], user_id=self.user,
                              media="photos", per_page=500, page=page, extras=PHOTO_EXTRAS)["photoset"]
                raw += r["photo"]
                if page >= int(r.get("pages") or 1):
                    return raw
                page += 1
        raw = self._cached(f"album-{album['id']}.json", build, refresh)
        out = []
        for p in raw:
            machine = (p.get("machine_tags") or "").split()
            typed = self.typed_machine_tags(p["id"], p.get("lastupdate")) if _needs_info(machine) else None
            out.append(photo_from_flickr(p, album, self.user, self.places, typed))
        return out

    def typed_machine_tags(self, photo_id: str, updated) -> list[str]:
        """A photo's machine tags as typed, from flickr.photos.getInfo. Kept
        until the photo changes on Flickr."""
        def build():
            tags = self.call("flickr.photos.getInfo", photo_id=photo_id)["photo"]["tags"]["tag"]
            return [t["raw"] for t in tags if str(t.get("machine_tag")) == "1"]
        return self._cached(f"info-{photo_id}-{updated}.json", build, max_age=-1)


def _count_missing(photos: list[dict]) -> dict:
    counts = {k: 0 for k in MISSING}
    for p in photos:
        for m in p["missing"]:
            counts[m] += 1
    return counts

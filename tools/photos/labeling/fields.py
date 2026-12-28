"""The fields the labeling tool can change, and how their values look.

A suggestion is a change to one field of one photo or album, from the value
the labeler saw to the value they propose. This module lists the fields,
checks proposed values, and converts between the tool's values and the way
Flickr stores them: a credit line at the end of the description, a date with a
precision, and machine tags for a photo's history.

Values, by kind of field:

    title, item        a single line of text ("" for no title, None for no item)
    description        text, without the credit line
    credit             None, or {"type": "photo" | "provided", "name": "Jane Doe"}
    date_taken         None (unknown), or {"date": "1993-03", "granularity": 4}
    acquired, original,
    digitized          None, or {"choice": "slidescan", "note": ""}; the note is
                       required with "other" and not allowed otherwise
    tags               each tag added or removed is its own change, so a reviewer
                       can approve one tag and reject another
"""

from __future__ import annotations

import datetime as dt
import html
import re

PHOTO, ALBUM = "photo", "album"
TARGETS = (PHOTO, ALBUM)

# Where a photo came from. Each field is a machine tag on Flickr
# (mitoc:digitized=slidescan); "other" adds a note
# (mitoc:digitizednote="..."). The keys are what's stored, so don't rename
# them once photos have them; the labels can change freely.
HISTORY = {
    "acquired": {
        "label": "How we got it",
        "choices": {
            "found": "found in MITOC office",
            "donated": "donated",
            "club": "taken for the club",
            "unknown": "unknown",
            "other": "other",
        },
    },
    "original": {
        "label": "Original",
        "choices": {
            "print": "print",
            "slide": "slide/transparency",
            "negative": "negative",
            "digital": "digital",
            "unknown": "unknown",
            "other": "other",
        },
    },
    "digitized": {
        "label": "How it was digitized",
        "choices": {
            "phone": "phone photo",
            "flatbed": "flatbed scanner",
            "slidescan": "sent out for slide scanning",
            "borndigital": "born digital",
            "unknown": "unknown",
            "other": "other",
        },
    },
}
MACHINE_NS = "mitoc"

# What each target's fields hold. Albums have no tags on Flickr, so an album's
# history is only a default the tool copies onto its photos ("apply to album"),
# never something stored on the album.
FIELDS = {
    PHOTO: {
        "title": "line",
        "description": "text",
        "credit": "credit",
        "date_taken": "date",
        "acquired": "history",
        "original": "history",
        "digitized": "history",
        "item": "item",
    },
    ALBUM: {
        "title": "line",
        "description": "text",
        "credit": "credit",
    },
}
TAG_FIELDS = ("tags_add", "tags_remove")   # photos only

# Flickr's date precision: 0 exact, 4 month, 6 year, 8 circa.
GRANULARITY = {0: "exact", 4: "month", 6: "year", 8: "circa"}
_DATE_SHAPE = {0: ("%Y-%m-%d", 10), 4: ("%Y-%m", 7), 6: ("%Y", 4), 8: ("%Y", 4)}

CREDIT_TYPES = {"photo": "Photo by", "provided": "Provided by"}
# The photo page's PHOTO_CREDIT pattern (_pages/about/photos.md), so the tool
# reads a credit exactly as the page will show it.
_CREDIT = re.compile(r"(?:^|\s)(Photos?:|Photos? by|Provided by)\s*([^\n]{1,80}?)\.?\s*$", re.I)
# Its ALBUM_CREDIT pattern: an album's credit can be anywhere in its
# description ("Provided by Joe Holmes. Ice climbing at Flume.").
_ALBUM_CREDIT = re.compile(r"(Photos?:|Photos? by|Provided by)\s*([^.\n]{1,80})", re.I)
CREDIT_NAME_MAX = 80


class InvalidValue(ValueError):
    """A proposed value that doesn't fit its field."""


# ---------------------------------------------------------------- change keys

def change_key(target: str, target_id: str, field: str, tag: str | None = None) -> str:
    """A change's name, the same in every batch: "photo/5412/title" or
    "photo/5412/tags_add/camelot". Reviews and the pending index use it."""
    parts = [target, str(target_id), field] + ([normalize_tag(tag)] if tag is not None else [])
    return "/".join(parts)


def parse_key(key: str) -> tuple[str, str, str, str | None]:
    parts = key.split("/")
    if len(parts) == 3:
        return parts[0], parts[1], parts[2], None
    if len(parts) == 4:
        return parts[0], parts[1], parts[2], parts[3]
    raise ValueError(f"not a change key: {key!r}")


# ----------------------------------------------------------------- validation

def check_field(target: str, field: str) -> str:
    """The field's kind; raises InvalidValue for a field the target doesn't have."""
    if target not in FIELDS:
        raise InvalidValue(f"unknown target {target!r}")
    if field not in FIELDS[target]:
        raise InvalidValue(f"{target}s have no field {field!r}")
    return FIELDS[target][field]


def check_value(target: str, field: str, value):
    """The proposed value, tidied (stripped of surrounding spaces); raises
    InvalidValue if it doesn't fit the field."""
    kind = check_field(target, field)
    if kind == "line":
        value = _line(value, field)
        if target == ALBUM and field == "title" and not value:
            raise InvalidValue("an album needs a title")
        return value
    if kind == "text":
        if not isinstance(value, str):
            raise InvalidValue("description must be text")
        value = value.strip()
        if split_credit(value, target)[1] is not None:
            raise InvalidValue("the description has a credit line: put it in the credit field instead")
        return value
    if kind == "item":
        if value is None:
            return None
        value = _line(value, field)
        _no_quotes(value, "the physical item")
        return value or None
    if kind == "credit":
        return _check_credit(value)
    if kind == "date":
        return _check_date(value)
    if kind == "history":
        return _check_history(field, value)
    raise AssertionError(kind)


def _line(value, field):
    if not isinstance(value, str):
        raise InvalidValue(f"{field} must be text")
    value = value.strip()
    if "\n" in value or "\r" in value:
        raise InvalidValue(f"{field} must be a single line")
    return value


def _no_quotes(value, what):
    if '"' in value:
        raise InvalidValue(f"{what} can't contain double quotes")


def _check_credit(value):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"type", "name"}:
        raise InvalidValue('credit must be {"type": ..., "name": ...}')
    if value["type"] not in CREDIT_TYPES:
        raise InvalidValue(f"credit type must be one of {', '.join(CREDIT_TYPES)}")
    # A trailing period would be read back as the end of the credit line.
    name = _line(value["name"], "credit name").rstrip(". ")
    if not name:
        raise InvalidValue("credit needs a name (or no credit at all)")
    if len(name) > CREDIT_NAME_MAX:
        raise InvalidValue(f"credit name must be at most {CREDIT_NAME_MAX} characters")
    return {"type": value["type"], "name": name}


def _check_date(value):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"date", "granularity"}:
        raise InvalidValue('date must be {"date": ..., "granularity": ...}')
    gran = value["granularity"]
    if gran not in _DATE_SHAPE:
        raise InvalidValue(f"granularity must be one of {sorted(_DATE_SHAPE)}")
    fmt, length = _DATE_SHAPE[gran]
    date = value["date"]
    if not isinstance(date, str) or len(date) != length:
        shape = {10: "YYYY-MM-DD", 7: "YYYY-MM", 4: "YYYY"}[length]
        raise InvalidValue(f"write {'a circa' if gran == 8 else 'an exact' if gran == 0 else 'a ' + GRANULARITY[gran]} date as {shape}")
    try:
        dt.datetime.strptime(date, fmt)
    except ValueError:
        raise InvalidValue(f"{date!r} is not a real date") from None
    return {"date": date, "granularity": gran}


def _check_history(field, value):
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) - {"choice", "note"} or "choice" not in value:
        raise InvalidValue('history must be {"choice": ..., "note": ...}')
    choice = value["choice"]
    if choice not in HISTORY[field]["choices"]:
        raise InvalidValue(f"{HISTORY[field]['label']}: {choice!r} is not one of the choices")
    note = _line(value.get("note") or "", "note")
    _no_quotes(note, "the note")
    if choice == "other" and not note:
        raise InvalidValue('"other" needs a note saying what it is')
    if choice != "other" and note:
        raise InvalidValue('only "other" takes a note')
    return {"choice": choice, "note": note}


# ----------------------------------------------------------------------- tags

def normalize_tag(tag: str) -> str:
    """A tag as the photo page compares it (normalizeTag): lowercase letters
    and digits only, so "Ice climbing" and "iceclimbing" are the same tag."""
    return re.sub(r"[^a-z0-9]", "", str(tag).lower())


def check_tag(tag) -> str:
    """A tag to add, as typed ("ice climbing"); Flickr keeps that for display
    and the page uses its normalized form."""
    if not isinstance(tag, str):
        raise InvalidValue("a tag must be text")
    tag = " ".join(tag.split())
    if not normalize_tag(tag):
        raise InvalidValue("a tag needs at least one letter or digit")
    if ":" in tag or "=" in tag:
        raise InvalidValue("tags can't contain : or = (those are for history fields)")
    _no_quotes(tag, "a tag")
    return tag


# --------------------------------------------------------------------- credit

def plain_text(description: str) -> str:
    """A Flickr description as plain text. Flickr sends it as HTML: line
    breaks as <br>, and & or quotes as &amp; or &quot;."""
    text = re.sub(r"<br\s*/?>", "\n", description or "", flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def split_credit(description: str, target: str = PHOTO) -> tuple[str, dict | None]:
    """A description as (body, credit), reading the credit as the photo page
    does: for a photo, a credit line at the end; for an album, a credit
    anywhere in it."""
    text = (description or "").strip()
    m = (_ALBUM_CREDIT if target == ALBUM else _CREDIT).search(text)
    if not m:
        return text, None
    kind = "provided" if m.group(1).lower().startswith("provided") else "photo"
    after = text[m.end():]
    if target == ALBUM:
        after = re.sub(r"^\s*\.", "", after)   # the period that ended the credit
    else:
        after = ""
    body = (text[:m.start()].rstrip() + (" " if text[:m.start()].strip() and after.strip() else "") + after.strip()).strip()
    return body, {"type": kind, "name": m.group(2).strip()}


def credit_line(credit: dict) -> str:
    prefix = "Photo: " if credit["type"] == "photo" else "Provided by "
    return prefix + credit["name"] + "."


def join_credit(body: str, credit: dict | None) -> str:
    """The description to write to Flickr: the body, then the credit line."""
    body = (body or "").strip()
    if not credit:
        return body
    return body + "\n\n" + credit_line(credit) if body else credit_line(credit)


# ---------------------------------------------------------------------- dates

def date_to_flickr(value: dict) -> tuple[str, int]:
    """(date_taken, granularity) for flickr.photos.setDates."""
    date = value["date"]
    padded = date + "-01-01"[len(date) - 4:] if len(date) < 10 else date
    return padded + " 00:00:00", value["granularity"]


def date_from_flickr(datetaken: str, granularity, unknown) -> dict | None:
    """The tool's date from Flickr's datetaken, datetakengranularity and
    datetakenunknown extras. Unknown dates are None: Flickr then fills in the
    upload day, which says nothing about when the photo was taken."""
    if str(unknown) == "1" or not datetaken:
        return None
    gran = int(granularity or 0)
    if gran not in _DATE_SHAPE:
        gran = 0
    return {"date": datetaken[:_DATE_SHAPE[gran][1]], "granularity": gran}


# --------------------------------------------------------------- machine tags

def history_tags(field: str, value) -> list[str]:
    """The machine tags that store one history field on Flickr, quoted as
    flickr.photos.addTags wants them."""
    if value is None:
        return []
    if field == "item":
        return [f'{MACHINE_NS}:item="{value}"']
    tags = [f"{MACHINE_NS}:{field}={value['choice']}"]
    if value.get("note"):
        tags.append(f'{MACHINE_NS}:{field}note="{value["note"]}"')
    return tags


_MACHINE = re.compile(rf"^{MACHINE_NS}:([a-z]+)=(.*)$", re.I)


def history_from_tags(raw_tags) -> dict:
    """A photo's history fields from its raw machine tags, e.g.
    ["mitoc:digitized=other", 'mitoc:digitizednote="phone, then cropped"'].
    Fields with no tag are left out. Unrecognized values are kept as they
    are, so the tool shows them instead of hiding them."""
    found = {}
    for raw in raw_tags:
        m = _MACHINE.match(raw.strip())
        if m:
            found[m.group(1).lower()] = m.group(2).strip().strip('"')
    out = {}
    for field in HISTORY:
        if field in found:
            out[field] = {"choice": found[field], "note": found.get(field + "note", "")}
    if found.get("item"):
        out["item"] = found["item"]
    return out

import pytest

from labeling import fields as F
from labeling.fields import InvalidValue


def test_change_keys_round_trip():
    assert F.change_key("photo", "5412", "title") == "photo/5412/title"
    assert F.change_key("photo", "5412", "tags_add", "Ice Climbing") == "photo/5412/tags_add/iceclimbing"
    assert F.parse_key("photo/5412/tags_add/iceclimbing") == ("photo", "5412", "tags_add", "iceclimbing")
    assert F.parse_key("album/72/title") == ("album", "72", "title", None)


@pytest.mark.parametrize("target,field", [("album", "date_taken"), ("album", "acquired"), ("photo", "people"), ("video", "title")])
def test_unknown_fields_are_refused(target, field):
    with pytest.raises(InvalidValue):
        F.check_value(target, field, "x")


def test_text_fields():
    assert F.check_value("photo", "title", "  Camelot roof  ") == "Camelot roof"
    assert F.check_value("photo", "title", "") == ""
    with pytest.raises(InvalidValue):
        F.check_value("photo", "title", "two\nlines")
    with pytest.raises(InvalidValue):
        F.check_value("album", "title", "  ")
    assert F.check_value("photo", "item", "  ") is None
    with pytest.raises(InvalidValue):
        F.check_value("photo", "item", 'Box "3"')


def test_description_cant_carry_a_credit_line():
    assert F.check_value("photo", "description", "Framing the roof.\n") == "Framing the roof."
    with pytest.raises(InvalidValue, match="credit field"):
        F.check_value("photo", "description", "Framing the roof.\n\nPhoto: Joe Holmes.")


def test_credit():
    assert F.check_value("photo", "credit", {"type": "photo", "name": " Jane Doe. "}) == {"type": "photo", "name": "Jane Doe"}
    assert F.check_value("photo", "credit", None) is None
    for bad in ({"type": "taken", "name": "x"}, {"type": "photo", "name": ""}, {"type": "photo", "name": "x" * 81}, {"name": "x"}):
        with pytest.raises(InvalidValue):
            F.check_value("photo", "credit", bad)


@pytest.mark.parametrize("desc,body,credit", [
    ("Framing the roof.\n\nPhoto: Joe Holmes.", "Framing the roof.", {"type": "photo", "name": "Joe Holmes"}),
    ("Photos by Jane Doe", "", {"type": "photo", "name": "Jane Doe"}),
    ("Old scan. Provided by MITOC office.", "Old scan.", {"type": "provided", "name": "MITOC office"}),
    ("Just a description.", "Just a description.", None),
    ("", "", None),
])
def test_split_credit_reads_what_the_photo_page_reads(desc, body, credit):
    assert F.split_credit(desc) == (body, credit)


@pytest.mark.parametrize("body,credit", [
    ("Framing the roof.", {"type": "photo", "name": "Joe Holmes"}),
    ("", {"type": "provided", "name": "Jane Doe"}),
    ("Two lines.\nOf story.", None),
])
def test_join_then_split_gives_back_the_same(body, credit):
    assert F.split_credit(F.join_credit(body, credit)) == (body, credit)


def test_join_credit_format():
    assert F.join_credit("Roof.", {"type": "photo", "name": "Joe Holmes"}) == "Roof.\n\nPhoto: Joe Holmes."
    assert F.join_credit("", {"type": "provided", "name": "Jane Doe"}) == "Provided by Jane Doe."


@pytest.mark.parametrize("value", [
    {"date": "1993-03-14", "granularity": 0},
    {"date": "1993-03", "granularity": 4},
    {"date": "1993", "granularity": 6},
    {"date": "1993", "granularity": 8},
])
def test_dates_round_trip_through_flickr(value):
    assert F.check_value("photo", "date_taken", value) == value
    taken, gran = F.date_to_flickr(value)
    assert F.date_from_flickr(taken, str(gran), "0") == value


def test_date_to_flickr_pads():
    assert F.date_to_flickr({"date": "1993", "granularity": 8}) == ("1993-01-01 00:00:00", 8)
    assert F.date_to_flickr({"date": "1993-03", "granularity": 4}) == ("1993-03-01 00:00:00", 4)


def test_unknown_flickr_date_is_none():
    assert F.date_from_flickr("2026-12-01 10:00:00", "0", "1") is None


@pytest.mark.parametrize("bad", [
    {"date": "1993-03", "granularity": 0},     # exact needs a day
    {"date": "1993-02-30", "granularity": 0},  # no such day
    {"date": "1993", "granularity": 5},
    {"date": "93", "granularity": 6},
])
def test_bad_dates(bad):
    with pytest.raises(InvalidValue):
        F.check_value("photo", "date_taken", bad)


def test_history_values():
    assert F.check_value("photo", "digitized", {"choice": "slidescan"}) == {"choice": "slidescan", "note": ""}
    assert F.check_value("photo", "acquired", {"choice": "other", "note": " found at Camelot "}) == {"choice": "other", "note": "found at Camelot"}
    for bad in ({"choice": "other"}, {"choice": "found", "note": "why"}, {"choice": "lent"}, {"choice": "other", "note": 'a "b"'}):
        with pytest.raises(InvalidValue):
            F.check_value("photo", "acquired", bad)


def test_history_machine_tags_round_trip():
    values = {
        "acquired": {"choice": "other", "note": "found at Camelot"},
        "digitized": {"choice": "slidescan", "note": ""},
        "item": "Slide box 3, sleeve 14",
    }
    tags = [t for field, v in values.items() for t in F.history_tags(field, v)]
    assert tags == ["mitoc:acquired=other", 'mitoc:acquirednote="found at Camelot"',
                    "mitoc:digitized=slidescan", 'mitoc:item="Slide box 3, sleeve 14"']
    assert F.history_from_tags(tags + ["camelot", "other:thing=1"]) == values


def test_tags():
    assert F.normalize_tag("Ice Climbing!") == "iceclimbing"
    assert F.check_tag("  ice   climbing ") == "ice climbing"
    for bad in ("!!!", "mitoc:item=x", 'say "hi"', 3):
        with pytest.raises(InvalidValue):
            F.check_tag(bad)


@pytest.mark.parametrize("desc,body,credit", [
    ("Provided by Joe Holmes. MITOC ice climbing at Flume Gorge.", "MITOC ice climbing at Flume Gorge.", {"type": "provided", "name": "Joe Holmes"}),
    ("Camelot. Photos by Jane Doe. Spring.", "Camelot. Spring.", {"type": "photo", "name": "Jane Doe"}),
    ("Winter School 2026.", "Winter School 2026.", None),
])
def test_album_credits_can_be_anywhere(desc, body, credit):
    assert F.split_credit(desc, "album") == (body, credit)
    assert F.split_credit(F.join_credit(body, credit), "album") == (body, credit)


def test_plain_text():
    assert F.plain_text("Inside &quot;the whale&quot;.<br/>Line &amp; more") == 'Inside "the whale".\nLine & more'

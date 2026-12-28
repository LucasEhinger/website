"""A walkthrough of the labeling tool's rules, step by step.

Runs a made-up label -> review -> apply cycle in a throwaway folder, using the
real roles.yml, and prints the status after each step. Nothing touches Flickr
or the repo's labels/ folder.

    python3 tools/photos/walkthrough.py          # print the steps
    python3 tools/photos/walkthrough.py --keep   # also keep the folder to look at the JSON files
"""
import json
import sys
import tempfile
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL_DIR))

from labeling.fields import InvalidValue          # noqa: E402
from labeling.store import NotAllowed, Store, load_people  # noqa: E402

people = load_people(TOOL_DIR / "roles.yml")
folder = Path(tempfile.mkdtemp(prefix="labels-demo-"))
cf = Store(folder, people, "cfolinus")
lucas = Store(folder, people, "lucasehinger")


def step(text):
    print(f"\n== {text}")


def show(store, bid):
    s = store.summary(store.batch(bid))
    print(f"   batch status: {s['status']}")
    for key, st in s["changes"].items():
        extra = f"  (by {st['by']}{': ' + st['note'] if st['note'] else ''})" if st["by"] else ""
        print(f"   {key:32} {st['state']:10} -> {json.dumps(st['value'])}{extra}")
    for r in s["requests"]:
        print(f"   batch sent back by {r['by']}: {r['note']}")


def refused(what, fn):
    try:
        fn()
        print(f"   !! {what}: allowed (unexpected)")
    except (NotAllowed, InvalidValue) as e:
        print(f"   refused, as it should be: {what}: {e}")


step("cfolinus starts a batch and suggests changes to photo 111 and album 900")
bid = cf.create_batch("Unlabeled 3")["id"]
cf.set_change(bid, "photo", "111", "title", "", "Framing the Camelot roof")
cf.set_change(bid, "photo", "111", "date_taken", None, {"date": "1993-03", "granularity": 4})
cf.set_change(bid, "photo", "111", "credit", None, {"type": "photo", "name": "Joe Holmes"})
cf.set_change(bid, "photo", "111", "digitized", None, {"choice": "slidescan"})
cf.set_change(bid, "photo", "111", "item", None, "Slide box 3, sleeve 14")
cf.add_tag(bid, "111", "camelot")
cf.add_tag(bid, "111", "construction")
cf.set_change(bid, "album", "900", "title", "Unlabeled", "Camelot construction, 1993")
cf.set_note(bid, "photo", "111", "Suggest grouping 'construction' under Program?")
print(f"   batch id: {bid}")
show(cf, bid)

step("Bad values and wrong people are refused")
refused("an exact date with no day", lambda: cf.set_change(bid, "photo", "111", "date_taken", None, {"date": "1993-03", "granularity": 0}))
refused("'other' with no note", lambda: cf.set_change(bid, "photo", "111", "acquired", None, {"choice": "other"}))
refused("a credit typed into the description", lambda: cf.set_change(bid, "photo", "111", "description", "", "Roof.\n\nPhoto: Joe Holmes."))
refused("lucasehinger editing cfolinus's batch", lambda: lucas.set_change(bid, "photo", "111", "title", "", "x"))
refused("reviewing a draft", lambda: lucas.decide(bid, "photo/111/title", "approve"))

step("cfolinus submits")
cf.submit(bid)
show(cf, bid)

step("lucasehinger reviews: approves most, makes the date 'circa', rejects a tag, sends the credit back")
lucas.accept_remaining(bid, "album", "900")
lucas.decide(bid, "photo/111/title", "approve")
lucas.decide(bid, "photo/111/date_taken", "edit", value={"date": "1993", "granularity": 8}, note="Only sure of the year")
lucas.decide(bid, "photo/111/tags_add/construction", "reject", note="Too vague")
lucas.decide(bid, "photo/111/credit", "send_back", note="Is it Joe or Jo Holmes?")
show(cf, bid)

step("cfolinus sees 'changes requested', fixes the credit, resubmits")
cf.reopen(bid)
cf.set_change(bid, "photo", "111", "credit", None, {"type": "photo", "name": "Jo Holmes"})
cf.submit(bid)
show(cf, bid)
print("   (decisions on unchanged fields still count; the changed credit needs a new look)")

step("cfolinus approves the rest of their own batch (self-review is allowed)")
cf.accept_remaining(bid)
show(cf, bid)

step("Only the applier can record writes to Flickr")
refused("cfolinus recording an apply", lambda: cf.record_apply(bid, {"photo/111/title": {"result": "applied"}}))

step("lucasehinger applies; pretend the date changed on Flickr meanwhile (a conflict)")
s = lucas.summary(lucas.batch(bid))
results = {k: {"result": "applied", "old": None, "new": st["value"]}
           for k, st in s["changes"].items() if st["state"] == "approved"}
results["photo/111/date_taken"] = {"result": "conflict", "old": {"date": "1994", "granularity": 6}, "note": "Flickr now says 1994"}
lucas.record_apply(bid, results)
show(cf, bid)

step("The pending index (what the 'pending' badges will use)")
for key, entries in cf.pending_index().items():
    for e in entries:
        print(f"   {key:32} {e['state']:10} in {e['batch']} ({e['batch_status']})")

print(f"\nFiles written under {folder}:")
for p in sorted(folder.rglob("*.json")):
    print("  ", p.relative_to(folder))
if "--keep" in sys.argv:
    print(f"\nKept. Look at them with:  open {folder}")
else:
    import shutil
    shutil.rmtree(folder)
    print("\n(Deleted. Run with --keep to look at the files.)")

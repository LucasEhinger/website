# Photo labeling tool: design notes

A tool for adding missing information (dates, places, descriptions, credits,
and where each photo came from) to the club's Flickr archive, which
`/about/photos` displays. Flickr stays the source of truth: approved changes
are written to Flickr, and the photo page shows them with no extra work.

As of December 2026 the archive has 21 albums and 269 photos. Six albums are
titled "Unlabeled" and many photos are undated. It will grow to hundreds of
albums.

This document has two parts:

- **[The prototype](#the-prototype)**: what we're building now, for two
  people (cfolinus and Lucas). Phases 1 to 3 (storage, a read-only browser,
  and label mode) are built; see [Picking up the work](#picking-up-the-work)
  to continue.
- **[Later](#later)**: what changes when more people use it.

---

# The prototype

## What it is

A small local web app that only listens on your own computer. To run it:

```
pip install -r tools/photos/requirements.txt              # once
cp tools/photos/local.example.yml tools/photos/local.yml  # once; set `me`
python3 tools/photos/labeler.py                           # then open http://localhost:5055
```

(Not port 5000: macOS uses that for AirPlay.)

```
 browser (localhost)        Python server                 shared state
 ───────────────────        ─────────────                 ────────────
 Label / Review / Apply ──► REST API ──► storage module ──► tools/photos/labels/*.json
 pages (plain JS)               │                             ▲ git pull / push
                                ├──► Flickr (public key, read; cached on disk)
                                └──► Flickr (OAuth, write) ◄── applier's machine only
```

- **Python and Flask** on the server; **plain JavaScript** in the page, like the
  rest of the site, so there's no build step.
- **Reads** use the same public API key as the photo page
  (`_data/photos.yml`), cached on disk so browsing doesn't hit Flickr's rate
  limit.
- **State** (suggestions, reviews, apply records) is JSON files in the repo,
  written to disk as you work. You share them with `git pull` and `git push`
  yourselves: the app never commits or pushes. It does show a read-only note
  ("2 batches changed since your last commit") so unpushed work is obvious.
- **Writes** to Flickr happen only on the applier's machine, which holds the
  API secret and OAuth token in a gitignored file. Nothing secret goes in the
  repo.
- **Nothing is published.** `tools/` is in Jekyll's `exclude` list in
  `_config.yml`, so none of this ends up on the site.

Three choices keep later versions easy to build (see [Later](#later)): every
write records a person's ID, the server checks roles on every request rather
than the page only hiding buttons, and all storage goes through one module.

## Branches

Work happens in Lucas's fork (`LucasEhinger/website`):

- `photo-viewer`: the photo page and full-screen viewer.
- `photo-labels`: branched from `photo-viewer`; the labeling tool and its data.

Merge `photo-viewer` into `photo-labels` after each viewer change, so the
labeling branch stays current. Merge `photo-labels` into `photo-viewer` only at
checkpoints. Neither goes to `mitoc/website` until both the viewer and the
labeling tool are ready.

- **Label data comes along when `photo-labels` is merged.** That's harmless,
  since `tools/` is never published. Before the `mitoc/website` PR, decide
  whether that history (a record of who changed what) belongs in the club repo.
- **Both branches edit `_data/photos.yml`.** Keep edits to separate sections
  to avoid merge conflicts.

## Roles

There are three abilities. A person can have any combination.

| | Label | Review | Apply |
|---|---|---|---|
| Browse; see missing info, pending changes and tag housekeeping | ✓ | ✓ | ✓ |
| Create, edit, submit or withdraw own batches; add new tags | ✓ | — | — |
| See status and notes | own batches | all | all |
| Approve, reject or edit a field; send a batch back | — | ✓ (own batches too) | — |
| Send approved changes back | — | — | ✓ |
| Dry run; write approved changes to Flickr | — | — | ✓ |

For the prototype both people label and review, and only Lucas applies, since
the Flickr API secret is on his machine. Reviewing your own batches is allowed;
the log records when it happens.

Grouping tags isn't done in the app: it's a hand edit to `_data/photos.yml`,
reviewed in the commit like any other change (see [Tags](#tags)).

Roles are set in a committed `tools/photos/roles.yml`. Each person sets who
they are in a gitignored `tools/photos/local.yml`. There is no login: it works
on the honor system.

## Workflow

```
Labeler                        Reviewer                        Applier (Lucas)
───────                        ────────                        ───────────────
git pull; run app
Label page: pick an album,
  select photos, fill fields
  (saved as you go)
Submit batch;
  commit and push ───────────► git pull; Review page:
                               3-way view per field
                               approve / reject / edit / note
"My batches" shows   ◄──────── commit and push
  status and notes
(fix and resubmit if
 sent back)                                                  ► git pull; Apply page:
                                                               fresh check against Flickr
                                                               dry run → Apply
                                                               commit and push the record
                                                               /about/photos shows the
                                                               changes once its cache expires
```

Split albums between you ("I'll take Unlabeled 1–3") to avoid labeling the
same photos. A "pending" badge on photos and a warning at review time catch
the occasional overlap, and the apply step's conflict check is the backstop.

### Batch status

A batch's status follows from its files:

```
draft → submitted → in review ─┬→ approved ─→ applied
                               │     └──(applier sends back)──┐
                               ├→ changes requested ◄──────────┘
                               │        └→ labeler edits → submitted
                               └→ rejected
apply finds Flickr changed → conflict → back to review
```

A batch can also be partly approved: decisions are per field, and the applier
writes the approved fields.

## Fields

### Photos

| Field | In the tool | Stored on Flickr as |
|---|---|---|
| Title | text | photo title |
| Description | text area | photo description, above the credit line |
| Date taken | date + precision | `date_taken` + granularity: 0 exact, 4 month, 6 year, 8 circa |
| Tags | free text, suggesting existing tags | tags |
| Credit | type + name | last line of the description |
| History | see below | machine tags |

Photos can't be moved between albums in the tool.

### Albums

Title, description and credit. Albums can't have tags on Flickr, so an
album's history is only a default in the tool: "apply to album" copies it (and
the album's credit, if wanted) onto each photo, and each photo can then be
changed, usually to fill in its own physical-item location.

### Credit

A type, chosen from a list, plus a name typed freely. The name box suggests
names already used, so "Joe Holmes" doesn't also become "J. Holmes".

| Type | Written as | Means |
|---|---|---|
| Photo by | `Photo: Jane Doe.` | the person who took it |
| Provided by | `Provided by Joe Holmes.` | whoever supplied the copy, when the photographer isn't known |

The tool writes the line itself, always as the last line of the description,
in exactly this form. That's the form the photo page reads (`PHOTO_CREDIT` in
`_pages/about/photos.md`); it also falls back to a credit in the album's
description. When the photographer is unknown and nobody provided it (a photo
found in the office), leave the credit empty: the history fields record that.

Description and credit are one Flickr field but two fields in the tool, so a
reviewer sees a credit change on its own and not buried in a description edit.

### History

Where a photo came from, to help match physical items to digital ones. Public
on Flickr, but the photo page doesn't show it. The labeling tool shows it,
lets you edit it, and lets you filter by it (for example, "digitized: unknown"
to find scans whose origin hasn't been recorded).

| Field | Choices | Machine tag |
|---|---|---|
| How we got it | found in MITOC office · donated · taken for the club · unknown · other | `mitoc:acquired=found` |
| Original | print · slide/transparency · negative · digital · unknown · other | `mitoc:original=slide` |
| How it was digitized | phone photo · flatbed scanner · sent out for slide scanning · born digital · unknown · other | `mitoc:digitized=slidescan` |
| Physical item | free text | `mitoc:item="Slide box 3, sleeve 14"` |

Choosing **other** opens a text box. The choice and the text are stored as two
tags (`mitoc:acquired=other` and `mitoc:acquirednote="found at Camelot"`), so
a value never has to hold a colon or be parsed apart.

Checked in phase 2, on other people's public photos:

- **Flickr includes machine tags in the ordinary tag list** the photo page
  reads, lowercased with spaces removed (`mitoc:digitized=slidescan`). The
  photo page needs a small change on `photo-viewer` to leave them out before
  any are written, or they'll show up as tags.
- **Album listings squash the text** (`mitoc:item=slidebox3sleeve14`). Choices
  survive that, since their stored names are already lowercase letters and
  digits. For a physical item or an "other" note, the tool also fetches the
  photo's full info (`flickr.photos.getInfo`), which keeps the tags as typed,
  and caches it until the photo next changes.

### Tags

Adding a tag should be easy; grouping one should take deliberate effort.

- **Adding a tag** is a Flickr change and goes through label → review → apply
  like any other. Labelers can type any tag. The box suggests existing ones and
  shows the stored form as you type (`ice climbing → iceclimbing`, since the
  photo page keeps only letters and digits; see `normalizeTag`). A new tag
  appears on the site in the "More" row with no further step.
- **Tags are suggested as additions or removals**, never as a full
  replacement, so two people's suggestions don't overwrite each other. Each
  tag added or removed is its own change, so a reviewer can approve one tag
  and reject another.
- **Grouping a tag** means editing `tag_groups` in `_data/photos.yml` by hand
  and committing it. Labelers can't create or assign groups, but they can
  attach a note ("suggest grouping under Place") that the reviewer sees.
- **Tag housekeeping**: a read-only page listing what needs that hand edit:
  - tags in no group;
  - tags of more than one word with no display name in `tag_labels`
    (`iceclimbing` needs one to show as "ice climbing");
  - "other" history values that recur, which may deserve a proper choice.

### Not in the prototype

People's names in photos. See [Later](#later).

## The screens

```
LABEL                                         REVIEW (batch by lucas, 14 changes)
┌────────┬──────────────────────┬─────────┐   ┌──────────────────────────────────────────┐
│Albums  │ ▢▢▢▢▢▢  thumbnails   │ Edit    │   │ [thumb] Photo 5412… "Unlabeled 3 – 07"    │
│Unlab 1 │ ▢▣▣▣▢▢  ●=missing    │ panel   │   │ field   on Flickr | they saw | proposed   │
│ (16 ●) │ ▢▢▢▢▢▢  ✎=drafted    │ (mixed) │   │ date    —         | —        | Mar 1993 ✓✗✎│
│Unlab 2 │         ◆=pending    │         │   │ tags    +camelot +construction       ✓✗✎ │
└────────┴──────────────────────┴─────────┘   │ [Accept remaining for this photo]        │
 My batches: 1 in review · 2 applied          │ note to labeler: [______________]        │
 2 batches changed since your last commit     │ [Accept remaining] [Reject remaining]    │
                                              └──────────────────────────────────────────┘
```

**Label**

- Albums on the left, each with the years its photos span and a count of
  photos that need information, under a search box. Every word typed must
  match the album's title, description, credit or years; a year finds any
  album whose photos span it ("1994" finds 1992–1995). Press `/` to search,
  Enter to open the first match, Escape to clear.
- Filters above the photos for each kind of missing information.
- **What counts as missing:** a title that's empty or just the album's title;
  no date, or Flickr's "date unknown"; a description that's empty or just
  repeats the title (the photo page hides those too); no credit on the photo
  or its album; no tag from the Place group; no history. Title, date, description
  and place make a photo "need info" (its red mark and its album's count).
  Credit and history don't: a credit is often unknowable, and almost no photo
  has history yet, so counting them would mark every photo. All six can be
  filtered on. Most photos lack a place for now, since the Place group in
  `_data/photos.yml` lists only Intervale and Camelot.
- A thumbnail grid. Badges show what's missing (●), what you've drafted (✎),
  and what has a pending suggestion in someone else's batch (◆). Clicking a
  photo opens it large, since faces and signs in old scans need a close look.
- An edit panel. With several photos selected (shift-click a range, or
  "select all in album"), it shows matching values and "mixed" for the rest;
  setting a field sets it on all of them.
- "My batches": each of your batches, its status, the decision on each field,
  and reviewers' notes.
- Keyboard: arrow keys move between photos; a key jumps to the next photo
  missing information.

**Review**

- A queue of submitted batches.
- For each changed field, three values: what's on Flickr now, what the labeler
  saw when they wrote the suggestion, and what they propose. If the first two
  differ, the photo changed since; it's flagged.
- Approve, reject or edit each field, or "accept remaining" and "reject
  remaining" for a photo or the whole batch. A note can go back with the
  decision; "request changes" sends the batch back to its author.
- A warning when another pending batch touches the same field.

Showing other people's pending values inside the label edit panel is deferred
until the trial run shows whether it's needed.

**As built in phase 3**, where it differs from the sketch above:

- "My batches" is a bar across the top, not a strip under the albums, with
  Submit, Reopen, Rename and Withdraw on each batch and a list of its changes.
  The unpushed-changes note is in the page header.
- Album fields are in an "Edit album" panel above the filters, next to "Apply
  to all photos".
- The edit panel is grouped (what it shows, when, where it came from, for
  reviewers) rather than one long list, and tags sit just under the
  description.
- Several photos selected: a field that differs shows "Mixed", and a change
  applies to all of them. Notes to reviewers are per photo, so they're hidden
  when several are selected.
- Since then (df67ab8, fitting the page to laptop screens): the current batch
  is in the one-row page header, and its name opens "My batches". The filters
  stay at the top of the grid as it scrolls. The photo stays at the top of the
  edit panel while its fields scroll. What's left is under "Laptop usability,
  next steps" in [Picking up the work](#picking-up-the-work).

**As built in phase 4**, where it differs from the sketch above:

- The page has tabs in its header: Label, Review (reviewers and appliers),
  Tags, and Apply (appliers only), each with its own address (`#/label`,
  `#/review?batch=…`, `#/tags`, `#/apply`). Old `#album=…&photo=…` links
  still open Label.
- The header's status button (your name, with a green dot when label files
  aren't committed or pushed) opens a menu with your roles, when Flickr was
  last read, Reload from Flickr, and the git lines that used to sit in the
  header.
- Review: the queue is a list on the left, the open batch on the right. Each
  change is a row: field, on Flickr now, what they saw ("the same" if
  nothing changed since), suggested, and the decision with Approve, Edit…,
  Reject, Send back… and Clear. "Request changes…" and the batch-wide
  "Accept remaining" and "Reject remaining" are at the top; the batch-wide
  ones ask first. A batch its author has reopened or withdrawn shows
  read-only, with a line saying why.
- Two flags on a change: amber "Changed on Flickr since they saw it", and a
  violet line when another batch, drafts included, suggests something for
  the same field.
- Tags: the housekeeping lists, with counts on Flickr and in open batches,
  and a ready-to-paste `tag_labels` block for tags typed with spaces.
- Apply is a placeholder until phase 6.

**Apply** (applier only)

- Approved changes, grouped by photo, checked fresh against Flickr. Anything
  whose current value no longer matches what the labeler saw is flagged as a
  conflict and not written.
- A dry run showing exactly what will be written, then Apply.
- "Send back" returns a change to review with a note.

## Files

```
tools/photos/
  labeler.py                 run this: the web server
  labeling/                  fields.py (fields, values, Flickr formats),
                             store.py (files, statuses, roles),
                             flickr.py (reading Flickr, what's missing),
                             review.py (the review queue, a batch beside
                             Flickr, tag housekeeping),
                             gitnote.py (the unpushed-changes note: the app's
                             only use of git)
  static/                    the page: index.html; common.js (shared helpers,
                             tabs, status menu); one script per tab: label.js,
                             review.js, tags.js; app.css, review.css, tags.css
  tests/                     python -m pytest tools/photos
  walkthrough.py             a made-up label → review → apply cycle, printed step by step
  requirements.txt           pip install -r tools/photos/requirements.txt
  roles.yml                  who can label, review, apply (committed)
  local.example.yml          copy to local.yml and set who you are
  local.yml                  who you are; applier's credential path (gitignored)
  .cache/                    Flickr read cache (gitignored)
  labels/
    batches/<batch>.json            written only by the batch's author
    reviews/<batch>.<person>.json   written only by that reviewer
    applied/<batch>.<person>.json   written only by that applier
```

A person's ID is their GitHub username in lowercase (`cfolinus`,
`lucasehinger`).

**Each file has exactly one writer**, so the two of you never get a merge
conflict in label data. When there are several review files for one batch,
the latest decision on each field wins. Batch names are
`<person>-<yyyymmdd>-<n>`, unique without coordination. JSON is written
pretty-printed with sorted keys, so diffs on GitHub are readable.

A batch holds only changed fields, each with the value the labeler saw
(`from`) and the suggestion (`to`):

```json
{
  "id": "cfolinus-20261228-1",
  "author": "cfolinus",
  "label": "Unlabeled 3",
  "status": "submitted",
  "revision": 1,
  "submitted_at": "2026-12-28T20:00:00.000Z",
  "photos": {
    "54123456789": {
      "date_taken": { "from": null, "to": { "date": "1993-03", "granularity": 4 } },
      "credit": { "from": null, "to": { "type": "photo", "name": "Joe Holmes" } },
      "digitized": { "from": null, "to": { "choice": "slidescan", "note": "" } },
      "tags_add": ["camelot", "construction"]
    }
  },
  "albums": {
    "72177720312345678": {
      "title": { "from": "Unlabeled", "to": "Camelot construction, 1993" }
    }
  },
  "notes": { "photo/54123456789": "Suggest grouping 'construction' under Program?" }
}
```

The author sets `status` to draft, submitted or withdrawn. `revision` counts
submissions. Every other status (in review, changes requested, approved,
applied, rejected) is worked out from the review and apply files.

Review and apply files are lists of events that only grow. A review event is a
decision on one change (approve, edit with a new value, reject, or send back
with a note), or "request changes" for the whole batch. Each records the value
it was about, so:

- an approval stops counting if the labeler later changes that value, but
  stays if they resubmit with the value unchanged;
- "send back" and "request changes" count only until the batch is resubmitted.

An apply event records a change written to Flickr (with its old and new
value), or why it wasn't (conflict, error). A change's state is its latest
event that still counts.

## Applying to Flickr

The applier needs the Flickr API key and secret and an OAuth token with write
permission for the club account. They live outside the repo; `local.yml`
points to them. The `flickrapi` Python package handles OAuth.

Flickr calls:

| Change | Call | Note |
|---|---|---|
| Title, description, credit | `flickr.photos.setMeta` | Needs title and description together; description and credit combine into one |
| Date taken | `flickr.photos.setDates` | `date_taken` and `date_taken_granularity` |
| Add tags, history | `flickr.photos.addTags` | Quote values with spaces |
| Remove a tag | `flickr.photos.removeTag` | Needs the tag's ID, from `flickr.photos.getInfo` |
| Album title, description | `flickr.photosets.editMeta` | Needs the title every time |

- Flickr allows about 3,600 calls an hour per key. A few hundred changes is
  well within that, but pause and retry on rate-limit errors.
- Every write goes in the apply record with its old value, and a small undo
  script can put old values back from it.
- The photo page caches the album index in the browser, so applied changes
  appear once that cache expires.

To settle in phase 6:

- **Re-approving a conflict.** After a conflict, Flickr's value still won't
  match what the labeler saw, so a plain check would flag it again. A
  reviewer's approval after the conflict should accept the value Flickr had
  at that point (the conflict event's `old`) as the new starting point.
- **Undated photos.** Check that `setDates` clears Flickr's "date unknown"
  flag, which the photo page reads (`datetakenunknown`).

The apply mode is built and tested against a stand-in for Flickr that records
the calls it would make. `tools/photos/APPLY_HANDOFF.md` (written in phase 6)
tells Lucas, or a Claude session on his machine, how to set up OAuth, run the
first real test on one photo, check the result, and undo it.

## Build order

0. ~~Create `photo-labels`~~ (done 2026-12-28) and settle this plan.
1. **Data and storage** (built 2026-12-28): the file formats, statuses, the
   pending-change index, person IDs on every write, with `pytest` tests. Add
   the gitignore entries.
2. **Read-only browser** (built 2026-12-28): Flask app, Flickr read cache,
   album list and photo grid, missing-info badges. Check how Flickr returns
   machine tags.
3. ~~**Label mode**~~ (built 2026-12-28): edit panel, selecting several
   photos, drafts saved as you go, credit and history fields, tag entry with
   suggestions, album fields, "apply to album", pending badges, "My batches",
   the unpushed-changes note.
4. ~~**Review mode**~~ (built 2026-12-28): three-way comparison, decisions
   per field, "accept remaining" and "reject remaining", notes, conflict
   warnings, tag housekeeping, tabs.
5. **Trial run**: each person labels an "Unlabeled" album and reviews the
   other's. Fix what you trip over.
6. **Apply mode**: dry run, conflict check, writes, apply record, undo script,
   tested against the stand-in for Flickr; write `APPLY_HANDOFF.md`.
7. **Real test** on Lucas's machine, on one photo, then one album. Before
   any history is written to Flickr, make the photo page leave out `mitoc:`
   machine tags (a small change on `photo-viewer`; deferred until then).

## Picking up the work

For whoever starts the next phase, including a new Claude session.

**Where things stand (2026-12-28).** Phases 1 to 4 are committed on
`photo-labels` (3771770 and adbc279 for phases 1 and 2; phases 3 and 4 and
the laptop fixes are the commits after them, `git log --oneline adbc279..`).
Nothing is pushed to `lucas` yet. Next is phase 5, the trial run.

**Working agreements**

- Ask cfolinus before committing, and don't push until asked. Push only to the
  `lucas` remote (Lucas's fork), never `origin`.
- Stop and ask when a design question comes up rather than guessing; record
  the answer in this document.
- Never put the Flickr API secret or OAuth token in the repo. Reads use only
  the public key in `_data/photos.yml`.
- Use the person IDs `cfolinus` and `lucasehinger` as display names; don't
  invent real names.
- `tools/photos/labels/` holds real label data. When trying things out, point
  the server somewhere else (below) so test edits don't end up in a commit.

**Running and checking**

```
python3 -m pytest tools/photos -q          # 149 tests, all passing
python3 tools/photos/labeler.py            # http://localhost:5055
python3 tools/photos/walkthrough.py        # the storage layer end to end
for f in tools/photos/static/*.js; do node --check "$f"; done   # syntax check
```

To try things without touching the real labels, or to be a second person:

```
python3 tools/photos/labeler.py --labels-dir /tmp/try-labels --port 5056
python3 tools/photos/labeler.py --labels-dir /tmp/try-labels --me lucasehinger --port 5057
```

Chrome refuses ports 5060 and 5061 (they're reserved for SIP), so pick
another spare port. Restart the server after changing Python code; static files are re-read on
each request. (A server left running from before a Python change answers new
routes with an HTML 404, which the page reports as "Unexpected token '<'".)
The first album load reads all of Flickr (about 1.5 s), then the disk cache in
`.cache/` serves it for an hour; `?refresh=1` or the page's Reload button
reads Flickr again.

Page behaviour (editing, selecting, undo, batches, album panel) was checked
with a throwaway script that drives headless Chrome over its DevTools protocol
and a scratch labels folder; it is not in the repo. To look at the page
without a person at the browser, a screenshot works too:

```
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new \
  --disable-gpu --hide-scrollbars --window-size=1440,900 \
  --virtual-time-budget=8000 --screenshot=/path/to/shot.png \
  "http://localhost:5055/#/label?album=<album id>&photo=<photo id>"
```

**What phase 3 built**

- `labeler.py` routes (all thin layers over the store; `InvalidValue` is a 400,
  `NotAllowed` a 403, a missing batch or photo a 404; writes run under a lock):
  `GET /api/label-state`, `POST /api/changes` (one or several photos, or an
  album), `DELETE /api/changes?key=...&key=...`, `POST /api/tags`,
  `POST /api/notes`, `POST /api/batches` and
  `POST /api/batches/<id>/{submit,reopen,withdraw,continue,rename}`,
  `GET /api/suggestions`, `POST /api/apply-to-album`, `GET /api/git-status`.
  Every write reply carries the person's fresh label state, so the page never
  has to guess.
- `labeling/store.py` gained `current_draft`, `my_drafts` and `continue_editing`.
  `labeling/gitnote.py` is the one place the app runs git.
- The page (`static/`): the edit panel (grouped as what it shows, when, where
  it came from, for reviewers), multi-select, the album panel, the batch bar
  and "My batches", the ✎ and ◆ badges. It uses a dark Lightroom-like palette
  with Hanken Grotesk headings; colors are variables at the top of `app.css`.
- The store already had the review and apply actions from phase 1 (`decide`,
  `decide_many`, `accept_all`, `request_changes`, `record_apply`), tested but
  with no routes or page yet; phase 4 renamed `accept_all` to
  `accept_remaining`. "My batches" already showed a reviewer's notes and
  decisions when those files exist.

**Decisions made in phase 3**

1. **Which batch edits go into.** The first edit starts a draft named after
   the album. The current draft is whichever of your drafts changed most
   recently; nothing extra is stored. Submitting leaves no current draft (or
   the next most recent one), so the next edit starts a fresh batch. "Start a
   new batch" asks for a name and makes an empty draft current.
2. **Where `from` comes from.** The server, from the Flickr cache. The page
   never sends it.
3. **Apply to album.** Sets a credit and/or any of the three history fields on
   every photo as ordinary photo changes. A photo that already has a value
   (on Flickr or in this draft) keeps it unless "Replace values photos
   already have" is ticked. The credit box starts from the album's credit.
   The physical item isn't in the panel (it's per item), though the route
   accepts it.
4. **Unpushed note.** `git status --porcelain --branch` on the labels folder:
   how many batches have new or changed files, and whether the branch is
   ahead of its upstream. Read-only; hidden outside a git repository.
5. **Suggestions.** Credit names come from every photo and album credit plus
   drafts. Tags come with how many photos use them.
6. **Editing something already in a submitted batch of yours.** The field
   says "You suggested X in <batch> (status)", and the new edit goes into the
   current draft; reviewers get the two-batches warning.
7. **Saving.** Each field saves when you leave it, with a "Saved" note and a
   per-field Undo. Saves go to the server one at a time, in order.
8. **Reopening.** A reopened batch becomes the current draft. Any other draft
   stays a draft; "Continue editing" in My batches switches back. Reopening
   doesn't resubmit, but resubmitting ends any "send back" and "request
   changes" a reviewer made (see Batch status), so their notes stop showing.
9. **Selecting several photos.** Shift-click (or shift+arrows) for a range,
   ⌘/Ctrl-click or the tick box to add or remove one, ⌘/Ctrl+A for all shown.
   A field that differs shows "Mixed"; changing it changes all of them. A tag
   change skips photos it doesn't apply to.
10. **Look.** The page is dark, with the photo grid darkest; orange means
    missing, pale ink selected, green your own drafts, violet someone else's
    suggestion.

**What phase 4 built**

- `labeling/store.py`: a "clear" decision (back to undecided);
  `accept_remaining` and `reject_remaining`, for a batch or one photo or
  album, which decide only changes still undecided (pending or conflict);
  each change's state now says which submission (`revision`) it was decided
  on.
- `labeling/review.py`: the queue (`queue`), a batch with each change beside
  Flickr's current value and other batches' suggestions (`batch_detail`),
  and tag housekeeping (`housekeeping`).
- `labeler.py` routes, all needing the review or apply role (the store then
  checks each action as in [Roles](#roles)): `GET /api/status` (who you are,
  when Flickr was read, git), `GET /api/review`, `GET /api/review/<id>`
  (`?refresh=1` reads Flickr afresh, which opening a batch does),
  `POST /api/review/<id>/decide` with `{"decisions": [{key, decision, value,
  note}]}`, `POST /api/review/<id>/remaining` with `{action: accept|reject,
  target, id}`, `POST /api/review/<id>/request-changes` with `{note}`, and
  `GET /api/housekeeping`. Each write replies with the batch as it now
  stands.
- The page: `app.js` became `label.js` (unchanged apart from using the shared
  helpers) beside `common.js`, `review.js` and `tags.js`. A tab registers
  itself with `Labeler.view(id, {show, reload})`. Review and Tags have their
  own stylesheets so they don't collide with `app.css`.

**Decisions made in phase 4** (questions 1 to 8 were in this document; 9 to
14 came up while building)

1. **Switching screens.** Tabs in the page header, each with its own address;
   Apply only for people with the apply role. The header was getting full,
   so the git note, Flickr's read time and Reload moved into a menu under
   the status button.
2. **The queue.** Batches that are submitted, in review or with changes
   requested, newest first, your own marked "yours". Not drafts, withdrawn,
   rejected or applied ones.
3. **Showing a batch.** One block per album or photo, albums first, then
   photos in album order. Flickr now, what they saw, and the suggestion, with
   the flags described under [The screens](#the-screens).
4. **Album and title for a photo.** Looked up in the album list, read afresh
   from Flickr when a batch is opened (about 1.5 s). The batch format is
   unchanged.
5. **Editing a value.** Every field except tags. Recorded as an "edit"
   decision with the new value and an optional note; the labeler sees it in
   My batches.
6. **"Accept remaining"** (renamed from "accept all", which read as if it
   overturned decisions), for a photo or album and for the whole batch. It
   approves only what's still undecided.
7. **Tag housekeeping** is the Tags tab: tags in no group, tags typed with
   spaces that have no `tag_labels` entry, and "other" history notes on two
   or more photos. Years and the highlight tag are left out.
8. **Notes.** Required when sending one change back and when requesting
   changes on a batch; optional on an edit.
9. **Taking back a decision.** A "Clear" button puts a change back to
   undecided; the record keeps who cleared it.
10. **"Reject remaining"** rejects only undecided changes; approvals stand.
11. **The other-batch warning** includes other people's drafts, so two people
    labeling the same album find out before either submits.
12. **Housekeeping counts** "other" notes in open batches as well as on
    Flickr, shown apart, since those batches may yet be rejected.
13. **Apply** shows a placeholder until phase 6.
14. **Page code** is split by tab: `common.js`, `label.js`, `review.js`,
    `tags.js`.

**Worth knowing for phase 5, the trial run**

- Label files are local until they're committed and pushed. To review each
  other's batches, each person commits their `tools/photos/labels/` files,
  pushes to `lucas`, and pulls the other's. The status menu says what isn't
  committed or pushed.
- Sending back one change, or requesting changes, makes the batch "Changes
  requested" until its author resubmits. Approvals and rejections carry over
  a resubmission (marked "in an earlier round") unless the labeler changed
  that value.
- A reviewer can review their own batch; the record shows who decided.
- The queue and a batch refresh when the Review tab is opened, after each
  decision, and with Reload; they don't update by themselves while someone
  else is reviewing.
- The "conflict" state comes only from applying (phase 6), so it won't show
  up in the trial.
- After the trial, the Tags tab lists the hand edits to `_data/photos.yml`
  (groups and display names) to commit with the site.
- Phase 4's Review and Tags screens were checked at 1100 to 1440px wide; see
  below for the Label screen.

**Laptop usability, next steps**

The page was measured at common laptop window sizes (1280×700 to 1512×860
after the browser's own toolbars) and a first round of fixes is in df67ab8.
All five items below are built on the phase 4 files (`label.js`, the end of
`app.css`, the album list and right-hand column in `index.html`).

1. **Back to the photos from the keyboard.** `Esc` in a field saves it and
   returns focus to the grid, so `N`, type, `Esc`, `N` needs no clicks.
   Tabbing past the last field also returns to the grid. (Not ⌘↓: on a Mac it
   already moves to the end of a text box.)
2. **Captions and selection.** When most photos share the album's title, show
   each photo's date or number instead. With several selected, use a thinner
   outline and let the tick boxes show the selection.
3. **"Edit album" in the edit panel.** Album editing opens in the right-hand
   column in place of the photo details (its own `<aside id="album-edit">`),
   instead of above the grid, where it pushed the photos off screen. The
   photo selection is kept. Done, `Esc` outside a field, picking a photo
   (click or arrow key) or opening another album brings the photo details
   back. (Chosen over a drawer over the grid.)
4. **Hide and show the album list.**
   - A "Hide albums" button at the top of the list, and the `[` key (only
     outside text fields, like `N` and `/`), fold it to a thin strip with an
     "Albums" button. That gives the grid about 264px, one or two more
     columns.
   - `/` opens it if hidden. The choice is remembered in the browser. The key
     goes in the shortcuts list and the button's tooltip.
   - Not Tab: it moves between the edit panel's fields and is how keyboard
     users reach them.
5. **Narrow windows**, built on the same toggle.
   - 1150 to 1280px: a narrower album list (about 13rem).
   - About 760 to 1150px: the list starts hidden and opens over the grid,
     keeping the grid and edit panel side by side (for working beside Flickr
     or a notes doc).
   - Below about 760px: stacked as now, but with the list folded.
   - As built: at 1150px and under the list always starts folded and that
     isn't remembered; opened, it closes after an album is picked, on `Esc`,
     or (over the grid) on a click outside it. The edit panel is 20rem there.
     Review and Tags keep their own 960px stacking.

Check each with screenshots and measurements at the laptop sizes, using a
scratch labels folder on a spare port, and leave it uncommitted until
cfolinus has looked at it on localhost. Once review mode has screens, measure
them the same way.

---

# Later

What changes once more people use the tool. None of this is in the prototype.

## Hosting and sign-in

The goal is a tool that anyone in the club can use, with or without a GitHub
account, and that bots can't spam. In between, it can be used by trusted club
members with GitHub accounts, as the prototype is.

The same pages can run against a hosted server, with the storage module
switched from JSON files in git to a database. Options for sign-in:

- MITOC trip-site accounts, if that site can act as a login provider (to check
  with whoever runs it);
- Google sign-in with a list of allowed people;
- invite links;
- an access gate in front of the hosted app.

The roles stay the same: many labelers, a few reviewers, and whoever holds the
Flickr credentials applies. Volunteers never hold the API secret.

## Suggestions from the photo page

A "Suggest info" link in the photo page's full-screen viewer, opening the
tool (or a form) for that photo, so anyone browsing can fill in what they
know.

## People's names

Should the archive name people in photos? It's valuable history, but it's
personal information on a public page. Approaches include naming only with
consent, or keeping names in a file only moderators hold rather than on
Flickr.

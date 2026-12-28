"""Clip library: free footage from Arjun's own list of Pexels clips, with no API call (v6.1.0).

The list lives in assets/clip_library/*.tsv.gz (one row per clip: id, category, query, seconds, width,
height, file, page slug, thumbnail name, author). It was pulled from Pexels once, so searching it costs
no Pexels requests. fetch_media.py uses it as the source "library", first in the order; Pexels / Pixabay
are only asked for shots the library can't fill.

No repeats in a channel: one Muse account makes one channel's videos, and fetch_media.py already keeps
every clip a video used in the channel ledger $WORK/used_clips.json. From v6.1.0 that ledger never
expires, so a clip is never offered to this channel again, from the library or from the Pexels API
(both use the id pexels-v<id>). After a video is DONE, `record` prints the rows for the sheet's
"Used Clips" tab (a copy anyone can read); `restore` puts that tab back into the ledger if $WORK is lost.

  python3 library.py stats   [--work <WORK>]          clips in the library, used by this channel, left
  python3 library.py search  --q "<words>" [--n 10]   test a search (prints the best matches)
  python3 library.py record  --job <dir>               after DONE: the rows for the "Used Clips" tab
  python3 library.py restore --work <WORK> --ids <file> put the tab's ids back into the ledger (one id a line)
"""
import argparse
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ASSETS_DIR, log, main_wrap, read_json, write_json  # noqa: E402

LIB_DIR = ASSETS_DIR / "clip_library"
MIN_W = 1280
STOP = set("the and with from into over under that this your their them they have will just very more most "
           "into onto some many much than then when what where which while about above below after before "
           "slow motion video footage shot clip close closeup view stock free".split())

_ROWS = None      # list of dicts (the active set)
_INDEX = None     # token -> list of row numbers
_SET = None       # the active set's name
DEFAULT_SET = "pexels_batch2"
_CACHE = {}       # set name -> (rows, index)


def _stem(w):
    for suf in ("ing", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text):
    return {_stem(w) for w in re.findall(r"[a-z]+", (text or "").lower()) if len(w) >= 3 and w not in STOP}


def sets():
    return sorted(f.name[:-7] for f in LIB_DIR.glob("*.tsv.gz"))


def use(name=None):
    """v6.5: choose which library a channel draws from. Each set is one file in assets/clip_library:
    pexels_batch2 (100K Pexels clips; Arjun: only for Hay's Mind / Hay's Safe Nights unless he says so) and
    all_sources (Arjun's 'Clip Library - All Sources' sheet, ~236K Pexels + Pixabay clips in 113 categories,
    28 Dec 2026). A style names its set in `clip_library_set`; blank means pexels_batch2, as before."""
    global _SET, _ROWS, _INDEX
    name = name or DEFAULT_SET
    if name not in sets():
        raise ValueError(f"clip library set '{name}' not found (have {', '.join(sets())})")
    _SET = name
    _ROWS, _INDEX = None, None
    return load()


def _add(rows, index, row, words):
    n = len(rows)
    rows.append(row)
    for t in words:
        index.setdefault(t, []).append(n)


def load():
    """read the active set's *.tsv.gz once (v1 rows: Pexels id + file; v2 rows: '#v2' header, any source + url)"""
    global _ROWS, _INDEX, _SET
    if _ROWS is not None:
        return _ROWS
    _SET = _SET or DEFAULT_SET
    if _SET in _CACHE:
        _ROWS, _INDEX = _CACHE[_SET]
        return _ROWS
    rows, index, seen = [], {}, set()
    f = LIB_DIR / f"{_SET}.tsv.gz"
    with gzip.open(f, "rt", encoding="utf-8") as fh:
        v2 = False
        for line in fh:
            if line.startswith("#v2"):
                v2 = True
                continue
            if not line.strip() or line.startswith("#"):
                continue
            if v2:
                p = (line.rstrip("\n").split("\t") + [""] * 11)[:11]
                cid, cat, q, dur, w, h, url, slug, thumb, author, page = p
                if cid in seen or not url.startswith("http"):
                    continue
                try:
                    w, h, dur = int(w or 0), int(h or 0), float(dur or 0)
                except ValueError:
                    continue
                if w < MIN_W or h <= 0 or w < h:
                    continue
                seen.add(cid)
                slug_words = slug.replace("-", " ")
                qw = re.sub(r"[()]", " ", q)
                row = {"cid": cid, "pid": cid.split("-v", 1)[-1], "cat": cat, "q": qw, "dur": dur, "w": w, "h": h,
                       "url": url, "slug": slug, "thumb": thumb, "author": author, "page": page,
                       "title": (slug_words.strip() or qw.strip() or cat)}
                row["_tt"] = tokens(slug_words) | tokens(qw)
                row["_tc"] = tokens(cat)
                row["_tg"] = set()
                _add(rows, index, row, row["_tt"] | row["_tc"])
                continue
            p = (line.rstrip("\n").split("\t") + [""] * 10)[:10]
            pid, cat, q, dur, w, h, file_, slug, thumb, author = p
            if not pid.isdigit() or pid in seen or not file_:
                continue
            try:
                w, h, dur = int(w or 0), int(h or 0), float(dur or 0)
            except ValueError:
                continue
            if w < MIN_W or h <= 0 or w < h:      # landscape, 1280 px and up only
                continue
            seen.add(pid)
            slug_words = re.sub(r"-?\d+$", "", slug).replace("-", " ")
            thumb_words = re.sub(r"-?\d+\.\w+$", "", thumb).replace("-", " ")
            row = {"cid": f"pexels-v{pid}", "pid": pid, "cat": cat, "q": q, "dur": dur, "w": w, "h": h, "file": file_,
                   "slug": slug, "thumb": thumb, "author": author,
                   "title": slug_words.strip() or q}
            # title words count most, then the search word and category, then the thumbnail tags
            row["_tt"] = tokens(slug_words) | tokens(q)
            row["_tc"] = tokens(cat)
            row["_tg"] = tokens(thumb_words)
            _add(rows, index, row, row["_tt"] | row["_tc"] | row["_tg"])
    _ROWS, _INDEX = rows, index
    _CACHE[_SET] = (rows, index)
    return _ROWS


def candidate(row):
    if row.get("url"):   # v2 row: Pexels or Pixabay, links stored as they are in Arjun's sheet
        src = row["cid"].split("-", 1)[0]
        return {"id": row["cid"], "kind": "video", "url": row["url"], "thumb": row["thumb"] or None,
                "page": row["page"], "author": row["author"],
                "license": "Pexels License" if src == "pexels" else "Pixabay Content License",
                "w": row["w"], "h": row["h"], "dur": row["dur"], "title": row["title"], "library": row["cat"]}
    pid = row["pid"]
    thumb = (f"https://images.pexels.com/videos/{pid}/{row['thumb']}?auto=compress&cs=tinysrgb&fit=crop&h=630&w=1200"
             if row["thumb"] else None)
    page = f"https://www.pexels.com/video/{row['slug']}/" if row["slug"] else f"https://www.pexels.com/video/{pid}/"
    return {"id": f"pexels-v{pid}", "kind": "video",
            "url": f"https://videos.pexels.com/video-files/{pid}/{row['file']}",
            "thumb": thumb, "page": page, "author": row["author"], "license": "Pexels License",
            "w": row["w"], "h": row["h"], "dur": row["dur"], "title": row["title"], "library": row["cat"]}


def search(q, want_video=True, n=40, used=None):
    """best library clips for a query: most query words in the title first, then category and tags.
    Ties are broken by a hash of query + id, so different queries spread over different clips."""
    if not want_video:
        return []          # the library holds video only; photos still come from the other sources
    load()
    qt = tokens(q)
    if not qt:
        return []
    import math
    total = len(_ROWS) or 1
    idf = {t: math.log(total / (1 + len(_INDEX.get(t, ())))) + 1 for t in qt}
    hits = {}
    for t in qt:
        for i in _INDEX.get(t, ()):
            hits[i] = hits.get(i, 0) + 1
    if not hits:
        return []
    need = 1 if len(qt) <= 2 else 2       # longer queries must match at least 2 words
    used = used or set()
    ranked = []
    for i, h in hits.items():
        if h < need:
            continue
        r = _ROWS[i]
        if r["cid"] in used:
            continue
        # rare words count more (a 'typewriter' beats an 'old'); a word in the title counts most
        w = sum(idf[t] * (3 if t in r["_tt"] else 2 if t in r["_tc"] else 1) for t in qt
                if t in r["_tt"] or t in r["_tc"] or t in r["_tg"])
        tie = int(hashlib.md5((q + r["cid"]).encode()).hexdigest()[:8], 16)
        ranked.append((-round(w, 1), -min(r["dur"], 20), tie, i))
    ranked.sort()
    return [candidate(_ROWS[i]) for *_, i in ranked[:n]]


# ---------- this channel's used clips (the ledger fetch_media.py writes) ----------

def ledger_file(work):
    return Path(work).expanduser() / "used_clips.json"


def channel_used(work):
    return set((read_json(ledger_file(work), default={}) or {}).keys())


def video_clip_ids(job):
    """ids of the stock clips a finished video really uses (media.json), library and API alike"""
    m = read_json(Path(job) / "media.json", default={}) or {}
    ids = []
    for v in (m.get("shots") or {}).values():
        cid = v.get("id") if isinstance(v, dict) else None
        if cid and str(cid).startswith(("pexels-", "pixabay-")) and not v.get("filled_from") and cid not in ids:
            ids.append(cid)
    return ids


def cmd_record(a):
    job = Path(a.job)
    ids = video_clip_ids(job)
    day = time.strftime("%Y-%m-%d")
    rows = [[c, job.name, c.split("-")[0], day] for c in ids]
    write_json(job / "used_clips_new.json", {"columns": ["Clip ID", "Video ID", "Source", "Date"], "rows": rows})
    led = channel_used(job.resolve().parent.parent)
    missing = [c for c in ids if c not in led]
    return {"video": job.name, "clips": len(ids), "not_in_ledger": missing,
            "sheet_rows_file": str(job / "used_clips_new.json"),
            "next": "append these rows to the 'Used Clips' tab by its column headers"}


def cmd_restore(a):
    work = Path(a.work).expanduser()
    ids = [ln.strip() for ln in Path(a.ids).read_text(encoding="utf-8").splitlines()
           if ln.strip().startswith(("pexels-", "pixabay-"))]
    led = read_json(ledger_file(work), default={}) or {}
    now, add = time.time(), 0
    for c in dict.fromkeys(ids):
        if c not in led:
            led[c] = {"job": "sheet", "t": now}
            add += 1
    work.mkdir(parents=True, exist_ok=True)
    write_json(ledger_file(work), led)
    return {"restored": add, "channel_total": len(led)}


def cmd_stats(a):
    rows = use(a.set)
    used = channel_used(a.work) if a.work else set()
    lib_used = sum(1 for r in rows if r["cid"] in used)
    cats = {}
    for r in rows:
        if r["cid"] not in used:
            cats[r["cat"]] = cats.get(r["cat"], 0) + 1
    low = sorted(cats.items(), key=lambda x: x[1])[:10]
    return {"library_clips": len(rows), "set": _SET, "sets": sets(),
            "used_by_channel": len(used), "library_used": lib_used, "library_left": len(rows) - lib_used,
            "categories": len(cats), "lowest_categories_left": low}


def cmd_search(a):
    use(a.set)
    used = channel_used(a.work) if a.work else set()
    t = time.time()
    res = search(a.q, True, a.n, used)
    return {"query": a.q, "found": len(res), "ms": int((time.time() - t) * 1000),
            "top": [{"id": c["id"], "title": c["title"], "category": c["library"], "dur": c["dur"],
                     "w": c["w"]} for c in res]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("stats"); p.add_argument("--work"); p.add_argument("--set")
    p = sub.add_parser("search"); p.add_argument("--q", required=True); p.add_argument("--n", type=int, default=10)
    p.add_argument("--work"); p.add_argument("--set")
    p = sub.add_parser("record"); p.add_argument("--job", required=True)
    p = sub.add_parser("restore"); p.add_argument("--work", required=True); p.add_argument("--ids", required=True)
    a = ap.parse_args()
    return {"stats": cmd_stats, "search": cmd_search, "record": cmd_record, "restore": cmd_restore}[a.cmd](a)


if __name__ == "__main__":
    main_wrap(main)

"""Eye of Wisdom videos (style eye_of_wisdom, 14 Dec 2026): slow AI pictures + chapter cards + YouTube timestamps.

Look measured on EYE OF WISDOM (youtube.com/watch?v=ZLcpFnYy1bc, 18 frames): pictures in two old-print looks (cream
etching on a black star field; navy / burnt orange / cream stipple woodblock) held 10-25 s with a slow zoom in and a
0.5 s crossfade; big white semibold captions in the middle (small at the bottom before the first chapter); a black
star-field card with a big bold italic serif title for every chapter, the voice pausing 3.2 s while music keeps
playing; faint dust, vignette, grain. A separate engine: folk_celestial / slowstory.py are not changed (it only
borrows slowstory's word timing, slot cutting and dust loop).

  python3 eyewisdom.py recipe   --job <dir> [--effect E] [--caption-style C] [--card-style K] [--music-mood M]
                                  [--footage-mix F] [--picture-seconds P]   (Sheet values; blank = default, or 'random')
                                                   -> eow_recipe.json (random drawn once from the job's name, kept)
  python3 eyewisdom.py chapters --job <dir>        -> checks chapters.json (Intro first, every start found in order)
  python3 eyewisdom.py plan     --job <dir>        -> eow_plan.json: voice cut at each chapter (in a pause), cards,
                                                      picture slots of 10-25 s per part (Muse then writes each 'scene')
  python3 eyewisdom.py prompts  --job <dir>        -> needs_muse.json: one picture prompt per slot (kinds a / b / c)
  python3 eyewisdom.py footage  --job <dir>        -> footage/timeline.json for the real-footage slots (kind f), then
      fetch_media.py --job <dir>/footage --style eye_of_wisdom --visuals stock --mode auto --sources <Sources|pexels,pixabay>
  python3 eyewisdom.py footage  --job <dir> --collect [--fallback]  -> media/pNNN.mp4; --fallback turns slots with no
                                                      clip into picture slots (then run prompts again)
  python3 eyewisdom.py music    --job <dir>        -> the mood's prompt for a music service, or --make: music.mp3 made
                                                      free with music_gen.py in that mood
  python3 eyewisdom.py check    --job <dir>        -> every picture there and usable, chapters ok
  python3 eyewisdom.py render   --job <dir> [--music music.mp3|none] [--music-db -22] [--logo png]
                                                   -> out/video.mp4, description.txt, timestamps.txt, then verify
  python3 eyewisdom.py verify   --job <dir>        -> cards once each, timestamps ok, voice + pauses = video (±1 s)

chapters.json: [{"title": "Intro", "starts_with": "<first words of the script>"},
                {"title": "Why Tonight Is NOT an Ordinary Night...", "starts_with": "<first words of that sentence>"}, ...]
Every command prints one JSON line ({"ok": ...}) like the other scripts.
"""
import argparse
import math
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ASSETS_DIR, StepError, load_style, log, main_wrap, probe, read_json, run, write_json  # noqa: E402
import plan as P  # noqa: E402
import slowstory as S  # noqa: E402  (borrowed, not changed: sentences, cut_slots, dust_loop)
import eow_fx as FX  # noqa: E402  (the options: effects, captions, cards, music moods, footage mix)

W, H, FPS = 1920, 1080, 30
SR = 48000
XF = 0.5                     # crossfade between two pictures
SRC_W, SRC_H = 2304, 1296    # pictures are prepared 1.2x the frame, so the zoom always stays inside the picture
CAP_FONT = ASSETS_DIR / "fonts" / "FiraSans-SemiBold.ttf"
CARD_FONT = ASSETS_DIR / "fonts" / "Merriweather-BlackItalic.ttf"
CARD_PX = 80
DRIFT = [(0.42, 0.40), (0.58, 0.42), (0.50, 0.36), (0.40, 0.58), (0.60, 0.58), (0.50, 0.50)]


def timed_words(job):
    """like slowstory.timed_words, but a word that starts a transcript cue gets that cue's start time (plan.at
    returns the previous cue's end there, so captions came up to 1 s early at every sentence start)."""
    sp, voice = job / "script.txt", job / "voice.mp3"
    if not sp.exists() or not voice.exists():
        raise StepError("eow_plan", "script.txt and voice.mp3 are needed first", retry=False)
    toks = sp.read_text(encoding="utf-8").split()
    counts = [len(P.words(t)) for t in toks]
    total = sum(counts)
    if total < 20:
        raise StepError("eow_plan", "script.txt has fewer than 20 words", retry=False)
    dur = probe(voice)["duration"]
    pts, src = P.time_points(job, total, dur)

    def at(w):
        for (w0, t0), (w1, t1) in zip(pts, pts[1:]):
            if w0 <= w < w1:
                return t0 + (t1 - t0) * (w - w0) / (w1 - w0)
        return pts[-1][1]
    out, k = [], 0
    for t, c in zip(toks, counts):
        out.append((at(k), t)); k += c
    return out, dur, src


def norm(s):
    return " ".join(P.words(s))


def style_of(job):
    return load_style("eye_of_wisdom")


def chap_cfg():
    c = style_of(None).get("chapters") or {}
    return float(c.get("card_seconds", 3.2)), float(c.get("fade_seconds", 0.4))


# ---------------------------------------------------------------- recipe (the Sheet's options)
def get_recipe(job):
    r = read_json(job / "eow_recipe.json", None)
    if not r:
        r = {"chosen": {}, "recipe": FX.resolve(job.resolve().name, {})}
        write_json(job / "eow_recipe.json", r)
    return r["recipe"]


def cmd_recipe(a):
    job = Path(a.job)
    old = (read_json(job / "eow_recipe.json", {}) or {}).get("chosen", {})
    given = {"effect": a.effect, "caption_style": a.caption_style, "card_style": a.card_style, "music_mood": a.music_mood,
             "footage_mix": a.footage_mix, "picture_seconds": a.picture_seconds}
    from_notes, titles = FX.from_notes(a.notes) if a.notes else ({}, [])
    for k, v in from_notes.items():
        if given.get(k) is None:
            given[k] = v
    if titles:
        write_json(job / "chapters_from_notes.json", titles)
    chosen = {k: (FX.clean(k, v) if v is not None else old.get(k, "")) for k, v in given.items()}
    rec = FX.resolve(job.resolve().name, chosen)
    write_json(job / "eow_recipe.json", {"chosen": chosen, "recipe": rec})
    return {"recipe": rec, "music_prompt": FX.MUSIC[rec["music_mood"]][0], "chapters_from_notes": titles,
            "next": "chapters.json: use chapters_from_notes as the titles (add Intro first) when given, else write 10-14"}


def cmd_music(a):
    job = Path(a.job)
    rec = get_recipe(job)
    prompt, mood = FX.MUSIC[rec["music_mood"]]
    if not a.make:
        return {"music_mood": rec["music_mood"], "music_prompt": prompt,
                "next": "make music.mp3 with the row's Music source using this prompt; free fallback: music --make"}
    pl = read_json(job / "eow_plan.json", {}) or {}
    secs = (pl.get("video_duration") or probe(job / "voice.mp3")["duration"]) + 3
    out = run([sys.executable, str(Path(__file__).resolve().parent / "music_gen.py"), "--job", str(job), "--mood", str(mood),
               "--seconds", f"{secs:.1f}", "--out", "music.mp3"], "eow_music", timeout=1800)
    return {"music_mood": rec["music_mood"], "generated": out.strip().splitlines()[-1][:300]}


# ---------------------------------------------------------------- chapters
def load_chapters(job):
    ch = read_json(job / "chapters.json", None)
    if not ch:
        raise StepError("eow_chapters", "chapters.json missing: write the chapter titles and where each starts "
                        "(take them from the Sheet's 'chapters' column when it is filled)", retry=False)
    if not isinstance(ch, list) or not all(isinstance(c, dict) and c.get("title") and c.get("starts_with") for c in ch):
        raise StepError("eow_chapters", "chapters.json: a list of {title, starts_with}", retry=False)
    return ch


def chapter_starts(job, tw):
    """word index where each chapter starts; every start must be a sentence start, in script order"""
    ch = load_chapters(job)
    if ch[0]["title"].strip().lower() != "intro":
        raise StepError("eow_chapters", "the first chapter must be 'Intro' (at 0:00, no card)", retry=False)
    if len(ch) < 3:
        raise StepError("eow_chapters", "YouTube needs at least 3 chapters (Intro + 2)", retry=False)
    sents = S.sentences(tw)
    starts, k = [], 0
    for s in sents:
        starts.append(k); k += len(s)
    heads = [norm(" ".join(t for _, t in s)) for s in sents]
    out, last = [], -1
    for i, c in enumerate(ch):
        want = norm(c["starts_with"])
        hit = next((j for j in range(last + 1, len(sents)) if want and heads[j].startswith(want)), None)
        if i == 0:
            hit = 0
        if hit is None:
            raise StepError("eow_chapters", f"chapter {i + 1} '{c['title']}': no sentence after the last chapter starts "
                                            f"with '{c['starts_with']}'", retry=False)
        out.append((c["title"].strip(), starts[hit], hit))
        last = hit
    bad = [t for t, _, _ in out if len(t) > 70]
    if bad:
        raise StepError("eow_chapters", f"titles over 70 characters: {bad[:3]}", retry=False)
    return out


def cmd_chapters(a):
    job = Path(a.job)
    tw, dur, _ = timed_words(job)
    cs = chapter_starts(job, tw)
    return {"chapters": len(cs), "titles": [t for t, _, _ in cs]}


# ---------------------------------------------------------------- voice: where to cut, the paused voice
def pcm(path):
    """mono float samples at SR"""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def quiet_cut(x, t, before=1.0, after=1.6):
    """the middle of the longest pause near a sentence start: the voice is cut there, never inside a word.
    Seen 14 Dec 2026: cutting at the quietest 30 ms cut 'you.' in half (quiet dips exist inside words), so the
    longest run of quiet 20 ms frames is used, and it must be at least 120 ms long."""
    import numpy as np
    a, b = max(0, int((t - before) * SR)), min(len(x), int((t + after) * SR))
    fr = SR // 50
    n = (b - a) // fr
    if n < 10:
        raise StepError("eow_plan", f"no audio around {t:.1f} s to cut at", retry=False)
    e = np.abs(x[a:a + n * fr]).reshape(n, fr).mean(axis=1)
    quiet = e < max(0.003, float(np.percentile(e, 5)) * 3)
    best, k = (0, 0), 0
    while k < n:
        if quiet[k]:
            j = k
            while j < n and quiet[j]:
                j += 1
            if j - k > best[1] - best[0]:
                best = (k, j)
            k = j
        else:
            k += 1
    if (best[1] - best[0]) * 20 < 120:
        raise StepError("eow_plan", f"no pause of 120 ms near {t:.1f} s: a chapter must start at a sentence start", retry=False)
    return (a + (best[0] + best[1]) * fr / 2) / SR


def fmt_ts(sec, long=False):
    sec = int(sec)
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    if long or h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------- plan
def cmd_plan(a):
    job = Path(a.job)
    st = style_of(job)
    card_s, _ = chap_cfg()
    rec = get_recipe(job)
    rlo, rhi = FX.seconds_range(rec)
    lo, hi = float(a.min or rlo), float(a.max or rhi)
    tw, vdur, src = timed_words(job)
    cs = chapter_starts(job, tw)
    x = pcm(job / "voice.mp3")
    cuts = [0.0]
    for title, wi, _ in cs[1:]:
        cuts.append(round(quiet_cut(x, tw[wi][0]), 3))
    cuts.append(round(vdur, 3))
    segs, slots, cards = [], [], []
    for i in range(len(cs)):
        a0, b0 = cuts[i], cuts[i + 1]
        if b0 - a0 < 10:
            raise StepError("eow_plan", f"chapter '{cs[i][0]}' is only {b0 - a0:.1f} s (YouTube: at least 10 s)", retry=False)
        v0 = a0 + i * card_s
        if i:
            cards.append({"title": cs[i][0], "voice_at": a0, "start": round(v0 - card_s, 3), "end": round(v0, 3)})
        w_end = cs[i + 1][1] if i + 1 < len(cs) else len(tw)
        ws = [(t - a0, tok) for t, tok in tw[cs[i][1]:w_end]]
        parts = S.cut_slots(ws, b0 - a0, lo, hi) if (b0 - a0) > hi else [ws]
        seg_slots = []
        for k, p in enumerate(parts):
            s0 = 0.0 if k == 0 else p[0][0]
            s1 = parts[k + 1][0][0] if k + 1 < len(parts) else b0 - a0
            seg_slots.append((s0, s1, " ".join(t for _, t in p)))
        old = {s.get("id"): s for s in (read_json(job / "eow_plan.json", {}) or {}).get("slots", [])}
        for s0, s1, text in seg_slots:
            sid = f"p{len(slots) + 1:03d}"
            keep = old.get(sid) or {}
            slots.append({"id": sid, "chapter": i, "start": round(v0 + s0, 3), "end": round(v0 + s1, 3), "text": text,
                          "scene": keep.get("scene", "") if keep.get("text") == text else "",
                          "footage_query": keep.get("footage_query", "") if keep.get("text") == text else ""})
        segs.append({"title": cs[i][0], "voice_start": a0, "voice_end": b0, "start": round(v0, 3), "end": round(v0 + b0 - a0, 3)})
    vid = round(vdur + card_s * (len(cs) - 1), 3)
    ts = [f"0:00 {cs[0][0]}"] + [f"{fmt_ts(c['start'], vid >= 3600)} {c['title']}" for c in cards]
    cyc = st.get("image_kind_cycle") or ["a", "b"]
    every = {"off": 0, "light": 6, "medium": 3}[rec["footage_mix"]]
    seed = sum(ord(c) for c in job.resolve().name)
    j = 0
    for k, s in enumerate(slots):
        # real footage: never the first slot, never two in a row, never the first slot after a card
        first_of_seg = k == 0 or slots[k - 1]["chapter"] != s["chapter"]
        if every and not first_of_seg and (k + seed) % every == every - 1 and slots[k - 1].get("kind") != "f":
            s["kind"] = "f"
            s["footage_query"] = s["footage_query"] or FX.FOOTAGE_QUERIES[(seed + k) % len(FX.FOOTAGE_QUERIES)]
        else:
            s["kind"] = cyc[j % len(cyc)]; j += 1
            s.pop("footage_query", None)
    write_json(job / "eow_plan.json", {"timing": src, "voice_duration": round(vdur, 3), "video_duration": vid,
                                       "card_seconds": card_s, "segments": segs, "cards": cards, "slots": slots,
                                       "timestamps": ts})
    lens = [s["end"] - s["start"] for s in slots]
    return {"chapters": len(cs), "cards": len(cards), "slots": len(slots), "timing": src,
            "seconds_min": round(min(lens), 1), "seconds_max": round(max(lens), 1), "video_seconds": vid,
            "timestamps": ts, "footage_slots": [s["id"] for s in slots if s["kind"] == "f"], "recipe": rec,
            "next": "write a 'scene' for every picture slot (kind a/b/c) in eow_plan.json, then run prompts; "
                    "for kind f slots you may change 'footage_query', then run footage"}


# ---------------------------------------------------------------- prompts / check
def cmd_prompts(a):
    job = Path(a.job)
    pl = read_json(job / "eow_plan.json", {}) or {}
    slots = pl.get("slots") or []
    if not slots:
        raise StepError("eow_prompts", "no eow_plan.json: run plan first", retry=False)
    empty = [s["id"] for s in slots if s.get("kind") != "f" and len((s.get("scene") or "").split()) < 4]
    if empty:
        raise StepError("eow_prompts", f"write a scene (at least 4 words) for: {', '.join(empty[:20])}", retry=False)
    st = style_of(job)
    kinds, tail = st["image_kinds"], st["image_style_tail"]
    need = []
    for s in slots:
        f = job / "media" / f"{s['id']}.png"
        if s.get("kind") == "f" or (f.exists() and f.stat().st_size > 10000):
            continue
        look = kinds.get(s.get("kind") or "a", kinds["a"])
        need.append({"shot": s["id"], "kind": "muse_image", "look": s.get("kind"), "dur": round(s["end"] - s["start"], 1),
                     "prompt": f"{s['scene'].strip().rstrip('.')}. Mystical cosmic illustration as {look}; {tail}",
                     "text": s["text"][:300], "save_as": f"media/{s['id']}.png"})
    write_json(job / "needs_muse.json", need)
    return {"pictures": len(slots), "to_make": len(need), "footage_slots": sum(1 for s in slots if s.get("kind") == "f"),
            "next": "make each picture in needs_muse.json (16:9, at least 1280 px wide, prompt as it is, one tool and "
                    "model for the whole video), save it at save_as, look at it, then run check"}


def cmd_check(a):
    job = Path(a.job)
    slots = (read_json(job / "eow_plan.json", {}) or {}).get("slots") or []
    if not slots:
        raise StepError("eow_check", "no eow_plan.json: run plan first", retry=False)
    missing, bad = [], []
    for s in slots:
        f = job / "media" / (f"{s['id']}.mp4" if s.get("kind") == "f" else f"{s['id']}.png")
        if not f.exists():
            missing.append(s["id"] + (" (footage: run footage --collect, or --fallback)" if s.get("kind") == "f" else "")); continue
        try:
            p = probe(f)
            if p["width"] < 1000 or not (1.5 <= p["width"] / max(1, p["height"]) <= 2.0):
                bad.append(f"{s['id']} ({p['width']}x{p['height']}: needs 16:9, at least 1280 wide)")
        except StepError as e:
            bad.append(f"{s['id']} ({e.msg})")
    if missing or bad:
        raise StepError("eow_check", "pictures missing: " + ", ".join(missing[:30]) + ("; " if missing and bad else "")
                        + ("not usable: " + ", ".join(bad[:10]) if bad else ""), retry=True)
    return {"pictures": len(slots)}


# ---------------------------------------------------------------- real footage slots (kind f)
def cmd_footage(a):
    """prepare: a timeline.json in <job>/footage for fetch_media.py (free-licence sources only, credited);
    --collect: copy the clips to media/pNNN.mp4 and add their credits; --fallback: slots with no clip become pictures"""
    import shutil
    job = Path(a.job)
    pl = read_json(job / "eow_plan.json", {}) or {}
    slots = pl.get("slots") or []
    fs = [s for s in slots if s.get("kind") == "f"]
    fd = job / "footage"
    if not a.collect:
        if not fs:
            return {"footage_slots": 0, "next": "nothing to fetch (footage_mix off)"}
        fd.mkdir(parents=True, exist_ok=True)
        scenes, mp = [], {}
        for n, s in enumerate(fs, 1):
            qs = [s.get("footage_query") or FX.FOOTAGE_QUERIES[n % len(FX.FOOTAGE_QUERIES)], "night sky stars", "calm nature night"]
            dur = round(s["end"] - s["start"] + XF, 2)
            scenes.append({"id": n, "text": s["text"], "queries": qs, "visual": "stock",
                           "shots": [{"dur": dur, "start": 0, "queries": qs}]})
            mp[f"s{n:04d}_0"] = s["id"]
        write_json(fd / "timeline.json", {"scenes": scenes})
        write_json(fd / "map.json", mp)
        return {"footage_slots": len(fs),
                "next": f"python3 fetch_media.py --job {fd} --style eye_of_wisdom --visuals stock --mode auto "
                        "--sources <the row's Sources, or pexels,pixabay>, then footage --collect"}
    mp = read_json(fd / "map.json", {}) or {}
    got, missing = [], []
    (job / "media").mkdir(parents=True, exist_ok=True)
    for sid, slot in mp.items():
        clip = next((p for p in sorted((fd / "media").glob(f"{sid}.*")) if p.suffix.lower() in (".mp4", ".mov", ".webm", ".m4v")), None)
        if clip:
            shutil.copyfile(clip, job / "media" / f"{slot}.mp4"); got.append(slot)
        else:
            missing.append(slot)
    cr = fd / "CREDITS.md"
    if cr.exists() and got:
        main = job / "CREDITS.md"
        head = main.read_text(encoding="utf-8") if main.exists() else "# Credits\n\nPictures: AI-generated with Muse for this video.\n"
        if "## Real footage" not in head:
            main.write_text(head.rstrip() + "\n\n## Real footage\n\n" + cr.read_text(encoding="utf-8"), encoding="utf-8")
    if missing and a.fallback:
        cyc = style_of(job).get("image_kind_cycle") or ["a", "b"]
        for k, s in enumerate(slots):
            if s["id"] in missing:
                s["kind"] = cyc[k % len(cyc)]
                s["scene"] = s.get("scene") or f"{s.get('footage_query') or 'a quiet night'} under a deep starry night sky"
                s.pop("footage_query", None)
        write_json(job / "eow_plan.json", pl)
        return {"footage_clips": len(got), "turned_into_pictures": missing,
                "next": "run prompts and make those pictures, then check"}
    return {"footage_clips": len(got), "missing": missing,
            "next": "check" if not missing else "fetch again, or footage --collect --fallback"}


# ---------------------------------------------------------------- captions
def chunks(words, max_words, max_chars, lines):
    """split one sentence's [(t, tok)] into the fewest caption chunks that fit, as even as possible, preferring
    breaks after a comma; never a 1-word tail (seen 14 Dec 2026: 'absence.' alone after a 7-word chunk)"""
    n = len(words)

    def fits(i, j):
        return j - i <= max_words and len(wrap(" ".join(t for _, t in words[i:j]), max_chars)) <= lines
    if n == 0:
        return []
    if fits(0, n):
        return [words]
    INF = float("inf")
    best, back = [INF] * (n + 1), [0] * (n + 1)
    best[0] = 0
    for j in range(1, n + 1):
        for i in range(max(0, j - max_words), j):
            if best[i] == INF or not fits(i, j):
                continue
            ln = j - i
            c = 10 + (ln - max_words * 0.7) ** 2 * 0.3
            if ln < 2:
                c += 40
            elif ln < 3:
                c += 8
            if j < n and not re.search(r"[,;:—–]['\"’”)]*$", words[j - 1][1]):
                c += 3
            if best[i] + c < best[j]:
                best[j], back[j] = best[i] + c, i
    if best[n] == INF:
        return [words[i:i + max_words] for i in range(0, n, max_words)]
    cuts, j = [], n
    while j > 0:
        cuts.append(j); j = back[j]
    cuts = [0] + cuts[::-1]
    return [words[cuts[k]:cuts[k + 1]] for k in range(len(cuts) - 1)]


def wrap(text, max_chars):
    """1 line if it fits, else 2 balanced lines"""
    if len(text) <= max_chars:
        return [text]
    ws = text.split()
    best = None
    for i in range(1, len(ws)):
        l1, l2 = " ".join(ws[:i]), " ".join(ws[i:])
        sc = max(len(l1), len(l2))
        if best is None or sc < best[0]:
            best = (sc, [l1, l2])
    return best[1] if best and best[0] <= max_chars + 4 else [text[:max_chars], text[max_chars:]] + ["", ""]


def caption_list(job, pl, tw, style="center_big"):
    """[(start, end, text, cap)] in video time; cap = the caption style's settings (eow_fx.CAPTIONS).
    Before the first chapter card every style uses the small bottom line (as the competitor does)."""
    segs = pl["segments"]
    card_s = pl["card_seconds"]
    out = []
    for i, sg in enumerate(segs):
        ws = [(t, tok) for t, tok in tw if sg["voice_start"] - 0.05 <= t < sg["voice_end"] - 0.02]
        mode = FX.INTRO_CAPTION if i == 0 else FX.CAPTIONS[style]
        pieces = []
        for sent in S.sentences(ws):
            pieces += chunks(sent, mode["words"], mode["chars"], mode["lines"])
        off = i * card_s
        for k, p in enumerate(pieces):
            a0 = max(sg["voice_start"], p[0][0] - 0.05)
            b0 = (pieces[k + 1][0][0] - 0.03) if k + 1 < len(pieces) else sg["voice_end"]
            out.append((a0 + off, max(a0 + off + 0.5, b0 + off), " ".join(t for _, t in p), mode))
    return out


def text_rgba(lines, font_path, px, shade=None, shadow=0.85, blur=7, stroke=0, tight=0.0):
    """RGBA picture of centred lines with a soft black shadow (no box); shade = (top, bottom) grey for card titles"""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import numpy as np
    font = ImageFont.truetype(str(font_path), px)
    lh = int(px * 1.18)
    pad = 40
    widths = [ImageDraw.Draw(Image.new("L", (1, 1))).textlength(l, font=font) for l in lines]
    w = int(max(widths)) + 2 * pad
    h = lh * len(lines) + 2 * pad
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    for k, l in enumerate(lines):
        d.text(((w - widths[k]) / 2, pad + k * lh), l, font=font, fill=255, stroke_width=stroke, stroke_fill=255)
    sh = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(min(255, v * 1.6) * shadow))
    sh = Image.fromarray(np.roll(np.array(sh), 3, axis=0))
    if tight:   # a second, close dark edge so thin letters stay readable on cream / bright parts (seen 14 Dec 2026)
        from PIL import ImageChops
        near = mask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.6)).point(lambda v: int(v * tight))
        sh = ImageChops.lighter(sh, near)
    if shade:
        top_c = shade[0] if isinstance(shade[0], (tuple, list)) else (shade[0],) * 3
        bot_c = shade[1] if isinstance(shade[1], (tuple, list)) else (shade[1],) * 3
        chans = [Image.fromarray(np.linspace(top_c[c], bot_c[c], h).astype(np.uint8)[:, None].repeat(w, 1)) for c in range(3)]
        col = Image.merge("RGB", chans)
    else:
        col = Image.new("RGB", (w, h), (255, 255, 255))
    top = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    top.paste(col, (0, 0), mask)
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    base.putalpha(sh)
    return Image.alpha_composite(base, top)


class Overlay:
    """an RGBA picture placed on the frame, blended with uint8 OpenCV maths"""
    def __init__(self, im, cx, cy):
        import numpy as np
        a = np.array(im)
        h, w = a.shape[:2]
        x0, y0 = int(cx - w / 2), int(cy - h / 2)
        cx0, cy0 = max(0, -x0), max(0, -y0)
        x0, y0 = max(0, x0), max(0, y0)
        w2, h2 = min(w - cx0, W - x0), min(h - cy0, H - y0)
        a = a[cy0:cy0 + h2, cx0:cx0 + w2]
        self.box = (x0, y0, w2, h2)
        self.rgb = np.ascontiguousarray(a[:, :, 2::-1])
        self.al = np.ascontiguousarray(a[:, :, 3])

    def draw(self, frame, k=1.0):
        import cv2
        if k <= 0.003:
            return
        x0, y0, w, h = self.box
        roi = frame[y0:y0 + h, x0:x0 + w]
        al = self.al if k >= 0.997 else cv2.convertScaleAbs(self.al, alpha=k)
        al3 = cv2.merge([al, al, al])
        fg = cv2.multiply(self.rgb, al3, scale=1 / 255)
        bg = cv2.multiply(roi, cv2.bitwise_not(al3), scale=1 / 255)
        frame[y0:y0 + h, x0:x0 + w] = cv2.add(fg, bg)


# ---------------------------------------------------------------- pictures in motion
def prep_picture(path):
    import cv2
    im = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if im is None:
        raise StepError("eow_render", f"can't read {path.name}", retry=False)
    h, w = im.shape[:2]
    s = max(SRC_W / w, SRC_H / h)
    im = cv2.resize(im, (int(math.ceil(w * s)), int(math.ceil(h * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    y0, x0 = (im.shape[0] - SRC_H) // 2, (im.shape[1] - SRC_W) // 2
    return im[y0:y0 + SRC_H, x0:x0 + SRC_W].copy()


def picture_frame(src, u, dur, k, seed):
    """u = seconds into the picture. Zoom in from 1.0 to 1+z; the point it zooms to drifts gently. The window is
    clamped inside the picture every frame, so a black edge can never show."""
    import cv2
    import numpy as np
    z = min(0.22, 0.045 + 0.0075 * dur)
    p = min(1.0, max(0.0, u / max(dur, 0.1)))
    zoom = 1.0 + z * p
    tx, ty = DRIFT[(seed + k * 5) % len(DRIFT)]
    f = (SRC_W / W) / zoom                      # source pixels per output pixel
    ww, hh = W * f, H * f
    cx = SRC_W * (0.5 + (tx - 0.5) * p)
    cy = SRC_H * (0.5 + (ty - 0.5) * p)
    cx = min(max(cx, ww / 2), SRC_W - ww / 2)
    cy = min(max(cy, hh / 2), SRC_H - hh / 2)
    M = np.float32([[1 / f, 0, W / 2 - cx / f], [0, 1 / f, H / 2 - cy / f]])
    return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def card_background(seed):
    import numpy as np
    import cv2
    rnd = np.random.default_rng(seed)
    bg = np.zeros((H, W, 3), np.uint8)
    n = 520
    xs, ys = rnd.integers(0, W, n), rnd.integers(0, H, n)
    for x, y in zip(xs, ys):
        v = int(rnd.uniform(60, 200))
        r = 1 if rnd.random() < 0.85 else 2
        cv2.circle(bg, (int(x), int(y)), r, (v, v, v), -1, lineType=cv2.LINE_AA)
    return bg


def card_title(title, number, style):
    """the chapter card's title picture in the chosen card style (all on the same black star field)"""
    from PIL import Image, ImageDraw
    lines = wrap(title, 30)[:2]
    if style == "gold":
        return text_rgba(lines, CARD_FONT, CARD_PX, shade=((246, 220, 160), (196, 146, 60)), shadow=0.6, blur=10)
    im = text_rgba(lines, CARD_FONT, CARD_PX, shade=(236, 158), shadow=0.6, blur=10)
    if style == "ornament":       # a thin line with a small four-point star under the title
        w, h = im.size
        out = Image.new("RGBA", (w, h + 70), (0, 0, 0, 0))
        out.alpha_composite(im, (0, 0))
        d = ImageDraw.Draw(out)
        cx, y = w // 2, h + 10
        d.line([(cx - 230, y), (cx - 26, y)], fill=(200, 200, 200, 200), width=2)
        d.line([(cx + 26, y), (cx + 230, y)], fill=(200, 200, 200, 200), width=2)
        d.polygon([(cx, y - 14), (cx + 5, y - 4), (cx + 14, y), (cx + 5, y + 4), (cx, y + 14), (cx - 5, y + 4),
                   (cx - 14, y), (cx - 5, y - 4)], fill=(225, 225, 225, 235))
        return out
    if style == "number":         # "CHAPTER 2" in small spaced capitals above the title
        tag = text_rgba(["C H A P T E R   " + " ".join(str(number))], CAP_FONT, 40, shade=(200, 175), shadow=0.5, blur=4)
        w = max(im.width, tag.width)
        out = Image.new("RGBA", (w, im.height + tag.height - 40), (0, 0, 0, 0))
        out.alpha_composite(tag, ((w - tag.width) // 2, 0))
        out.alpha_composite(im, ((w - im.width) // 2, tag.height - 40))
        return out
    return im


def footage_clip(job, s, dur, k):
    """a real-footage slot made ready once: 1920x1080, 30 fps, 0.8x speed (calmer), looped if short, and graded
    into the style's own colours (sepia like the etchings, or navy and orange like the woodblocks)"""
    out = job / "render" / "eow" / f"{s['id']}_ft.mp4"
    if out.exists() and abs(probe(out)["duration"] - dur) < 0.1:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    grade = ("colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131,eq=contrast=1.08:brightness=-0.04"
             if k % 2 == 0 else
             "eq=saturation=0.75:brightness=-0.05,colorbalance=rs=-0.12:gs=-0.04:bs=0.16:rh=0.14:gh=0.05:bh=-0.12")
    vf = (f"setpts=1.25*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},{grade},"
          "gblur=sigma=0.6,format=yuv420p")
    tmp = out.with_suffix(".part.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(job / "media" / f"{s['id']}.mp4"), "-t", f"{dur:.3f}",
         "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", str(tmp)], "eow_render", timeout=1800)
    tmp.replace(out)
    return out


class Footage:
    """reads a prepared clip frame by frame (only forwards, as the render goes)"""
    def __init__(self, path):
        import cv2
        self.cap = cv2.VideoCapture(str(path))
        self.i, self.last = -1, None

    def at(self, u):
        import numpy as np
        want = max(0, int(u * FPS))
        while self.i < want:
            ok, fr = self.cap.read()
            if not ok:
                break
            self.i += 1
            self.last = fr
        return self.last.copy() if self.last is not None else np.zeros((H, W, 3), np.uint8)

    def close(self):
        self.cap.release()


# ---------------------------------------------------------------- audio
def paused_voice(job, pl):
    """voice.mp3 cut at every chapter (in a pause) with card_seconds of silence for each card -> voice_paused.wav"""
    import numpy as np
    x = pcm(job / "voice.mp3")
    gap = np.zeros(int(round(pl["card_seconds"] * SR)), np.float32)
    parts = []
    for i, sg in enumerate(pl["segments"]):
        a, b = int(round(sg["voice_start"] * SR)), int(round(sg["voice_end"] * SR))
        if i:
            parts.append(gap)
        seg = x[a:b].copy()
        n = min(len(seg), SR // 100)            # 10 ms fades at the cut points: no click
        if n:
            seg[:n] *= np.linspace(0, 1, n, dtype=np.float32); seg[-n:] *= np.linspace(1, 0, n, dtype=np.float32)
        parts.append(seg)
    y = np.clip(np.concatenate(parts), -1, 1)
    out = job / "voice_paused.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    return out, len(y) / SR


# ---------------------------------------------------------------- render
def cmd_render(a):
    import cv2
    job = Path(a.job)
    pl = read_json(job / "eow_plan.json", {}) or {}
    if not pl.get("slots"):
        raise StepError("eow_render", "no eow_plan.json: run plan first", retry=False)
    cmd_check(a)
    t0 = time.time()
    card_s, fade = chap_cfg()
    tw, vdur, _ = timed_words(job)
    voice, adur = paused_voice(job, pl)
    vid = pl["video_duration"]
    if abs(adur - vid) > 0.1:
        raise StepError("eow_render", f"paused voice {adur:.2f} s but the plan says {vid:.2f} s: run plan again")
    seed = sum(ord(c) for c in job.resolve().name)
    slots, cards, segs = pl["slots"], pl["cards"], pl["segments"]
    pics = {}

    rec = get_recipe(job)
    feet = {}

    def pic(k):
        if k not in pics:
            if len(pics) > 3:
                pics.pop(min(pics))
            pics[k] = prep_picture(job / "media" / f"{slots[k]['id']}.png")
        return pics[k]

    def frame_of(k, t):
        """slot k's frame at video time t: a picture with its slow zoom, or a graded real-footage clip"""
        s = slots[k]
        d = s["end"] - s["start"] + XF
        if s.get("kind") == "f":
            if k not in feet:
                for old in [x for x in feet if x < k - 1]:
                    feet.pop(old).close()
                feet[k] = Footage(footage_clip(job, s, d, k))
            return feet[k].at(t - (s["start"] - XF / 2))
        return picture_frame(pic(k), t - s["start"], d, k, seed)

    # captions and card titles, made once
    caps = caption_list(job, pl, tw, rec["caption_style"])
    cap_ov = []
    for s0, s1, text, cap in caps:
        txt = text.upper() if cap["upper"] else text
        im = text_rgba(wrap(txt, cap["chars"])[:cap["lines"]], FX.FONTS / cap["font"], cap["px"], shadow=0.9,
                       blur=9 if cap["px"] > 70 else 5, tight=0.75 if "Italic" in cap["font"] else 0.5)
        cap_ov.append((s0, s1, Overlay(im, W / 2, H * cap["y"])))
    card_bg = card_background(seed)
    card_ov = [Overlay(card_title(c["title"], n + 2, rec["card_style"]), W / 2, H / 2) for n, c in enumerate(cards)]
    logo = None
    if a.logo and Path(a.logo).exists():
        from PIL import Image
        li = Image.open(a.logo).convert("RGBA"); li.thumbnail((180, 180))
        logo = Overlay(li, 60 + li.width / 2, 50 + li.height / 2)

    dust = S.dust_loop(Path(a.work).expanduser())
    music = None if (a.music or "none") == "none" else Path(a.music)
    if music and not music.is_absolute():
        music = job / music
    out = job / "out" / "video.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part.mp4")
    fx_in, fc = FX.effect_graph(rec["effect"], dust, Path(a.work).expanduser(), W, H, FPS, 1)
    vi = 1 + len(fx_in) // 4                     # the voice's input number (each loop input is 4 args)
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    args += fx_in + ["-i", str(voice)]
    if music and music.exists():
        args += ["-stream_loop", "-1", "-i", str(music)]
        fc += (f"[{vi + 1}:a]aresample={SR},volume={a.music_db}dB,afade=t=in:d=1.5,afade=t=out:st={max(0, vid - 3):.2f}:d=3[mu];"
               f"[{vi}:a]aresample={SR}[vo];[vo][mu]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.0,aresample={SR}[a]")
    else:
        fc += f"[{vi}:a]aresample={SR},loudnorm=I=-14:TP=-1.0,aresample={SR}[a]"
    args += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{vid:.3f}", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "20", "-maxrate", "12M", "-bufsize", "24M", "-c:a", "aac", "-ar", str(SR), "-b:a", "192k",
             "-movflags", "+faststart", str(tmp)]
    log("run: " + " ".join(args)[:300])
    proc = subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    n = int(math.ceil(vid * FPS))
    seg_of_slot = [s["chapter"] for s in slots]
    si, ci = 0, 0
    try:
        for fi in range(n):
            t = fi / FPS
            while si + 1 < len(slots) and t >= slots[si + 1]["start"] - XF / 2 and seg_of_slot[si + 1] == seg_of_slot[si]:
                si += 1
            while si + 1 < len(slots) and t >= slots[si + 1]["start"] and seg_of_slot[si + 1] != seg_of_slot[si]:
                si += 1
            card = next((k for k, c in enumerate(cards) if c["start"] <= t < c["end"]), None)
            if card is not None:
                c = cards[card]
                u, d = t - c["start"], c["end"] - c["start"]
                k = min(1.0, u / 0.5, (d - u) / 0.5)
                frame = card_bg.copy() if k >= 1 else cv2.convertScaleAbs(card_bg, alpha=max(0.0, min(1.0, u / 0.25, (d - u) / 0.25)))
                card_ov[card].draw(frame, max(0.0, k))
            else:
                s = slots[si]
                sg = segs[s["chapter"]]
                frame = frame_of(si, t)
                nxt = si + 1
                if nxt < len(slots) and slots[nxt]["chapter"] == s["chapter"] and t >= slots[nxt]["start"] - XF / 2:
                    pass   # (si already moved on at the start of the crossfade)
                prv = si - 1
                if prv >= 0 and slots[prv]["chapter"] == s["chapter"] and t < s["start"] + XF / 2:
                    w_ = (t - (s["start"] - XF / 2)) / XF
                    old = frame_of(prv, t)
                    frame = cv2.addWeighted(frame, w_, old, 1 - w_, 0)
                g = 1.0
                if s["chapter"] > 0:
                    g = min(g, (t - sg["start"]) / fade)
                if s["chapter"] < len(segs) - 1:
                    g = min(g, (sg["end"] - t) / fade)
                if g < 1:
                    frame = cv2.convertScaleAbs(frame, alpha=max(0.0, g))
                while ci < len(cap_ov) and cap_ov[ci][1] <= t:
                    ci += 1
                if ci < len(cap_ov) and cap_ov[ci][0] <= t < cap_ov[ci][1]:
                    c0, c1, ov = cap_ov[ci]
                    ov.draw(frame, max(0.0, min(1.0, (t - c0) / 0.12, (c1 - t) / 0.12, g)))
                if logo:
                    logo.draw(frame, 0.9 * g)
            proc.stdin.write(frame.tobytes())
            if fi % (FPS * 10) == 0:
                el = time.time() - t0
                write_json(job / "state" / "render_progress.json",
                           {"done": fi, "total": n, "eta_min": round(el / max(1, fi) * (n - fi) / 60, 1)})
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise StepError("eow_render", "ffmpeg failed: " + "\n".join(err.strip().splitlines()[-5:]))
    p = probe(tmp)
    if (p["width"], p["height"]) != (W, H) or not p["has_audio"] or abs(p["duration"] - vid) > 1.0:
        raise StepError("eow_render", f"render check failed: {p['width']}x{p['height']}, audio {p['has_audio']}, "
                                      f"{p['duration']:.1f} s for {vid:.1f} s")
    tmp.replace(out)
    write_texts(job, pl)
    credits = job / "CREDITS.md"
    if not credits.exists():
        credits.write_text("# Credits\n\nPictures: AI-generated with Muse for this video.\n"
                           + ("Music: see the music file's source.\n" if music else ""), encoding="utf-8")
    write_json(job / "state" / "render_progress.json", {"done": n, "total": n, "eta_min": 0})
    for f_ in feet.values():
        f_.close()
    v = cmd_verify(a)
    return {"video": str(out), "recipe": rec, "duration": round(p["duration"], 2), "pictures": len(slots), "cards": len(cards),
            "captions": len(caps), "minutes_taken": round((time.time() - t0) / 60, 1), "timestamps": pl["timestamps"],
            "verify": v}


def write_texts(job, pl):
    ts = pl["timestamps"]
    (job / "timestamps.txt").write_text("\n".join(ts) + "\n", encoding="utf-8")
    intro = (job / "description_intro.txt")
    head = intro.read_text(encoding="utf-8").strip() if intro.exists() else ""
    body = (head + "\n\n" if head else "") + "Timestamps:\n" + "\n".join(ts) + "\n"
    (job / "description.txt").write_text(body, encoding="utf-8")


# ---------------------------------------------------------------- verify
def cmd_verify(a):
    """cards appear once each (measured on the video), timestamps follow YouTube's rules, voice + pauses = video"""
    import numpy as np
    job = Path(a.job)
    pl = read_json(job / "eow_plan.json", {}) or {}
    v = job / "out" / "video.mp4"
    if not v.exists():
        raise StepError("eow_verify", "no out/video.mp4: render first", retry=False)
    p = probe(v)
    vdur = probe(job / "voice.mp3")["duration"]
    want = vdur + pl["card_seconds"] * len(pl["cards"])
    probs = []
    if abs(p["duration"] - want) > 1.0:
        probs.append(f"video {p['duration']:.2f} s, voice + pauses {want:.2f} s")
    # timestamps
    secs = []
    for line in pl["timestamps"]:
        m = re.match(r"^(?:(\d+):)?(\d+):(\d\d) ", line)
        if not m:
            probs.append(f"bad timestamp line '{line}'"); continue
        secs.append(int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3)))
    if not secs or secs[0] != 0:
        probs.append("the first timestamp must be 0:00")
    if len(secs) < 3:
        probs.append("YouTube needs at least 3 timestamps")
    if any(b <= a_ for a_, b in zip(secs, secs[1:])):
        probs.append("timestamps do not go up")
    if secs and secs[-1] >= p["duration"]:
        probs.append("a timestamp is past the end of the video")
    ends = secs[1:] + [p["duration"]]
    short = [pl["timestamps"][k] for k, (s0, s1) in enumerate(zip(secs, ends)) if s1 - s0 < 10]
    if short:
        probs.append(f"chapters under 10 s: {short}")
    # cards, measured: 4 frames a second, small. A card is grey only (no colour: the pictures are cream / sepia /
    # orange / navy), dark at the top and bottom, with a bright title in the middle. Seen 14 Dec 2026: dark etching
    # pictures with a caption pass the brightness test alone, so the colour test is needed too.
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(v), "-vf", "fps=4,scale=192:108,format=yuv444p", "-f", "rawvideo",
                          "-"], capture_output=True, check=True).stdout
    yuv = np.frombuffer(raw, np.uint8).reshape(-1, 3, 108, 192)
    fr = yuv[:, 0]
    chroma = (np.abs(yuv[:, 1].astype(np.int16) - 128) + np.abs(yuv[:, 2].astype(np.int16) - 128)).reshape(len(fr), -1)
    edge = np.concatenate([fr[:, :30, :].reshape(len(fr), -1), fr[:, 78:, :].reshape(len(fr), -1)], axis=1)
    mid = fr[:, 38:70, 30:162].reshape(len(fr), -1)
    is_card = ((np.percentile(chroma, 99, axis=1) <= 3) & (np.percentile(edge, 99.5, axis=1) < 70)
               & (edge.mean(axis=1) < 16) & (mid.max(axis=1) > 110))
    runs, k = [], 0
    while k < len(is_card):
        if is_card[k]:
            j = k
            while j < len(is_card) and is_card[j]:
                j += 1
            if (j - k) / 4 >= 1.2:
                runs.append((k / 4, j / 4))
            k = j
        else:
            k += 1
    found = []
    for c in pl["cards"]:
        hits = [r for r in runs if r[0] < c["end"] and r[1] > c["start"]]
        found.append(len(hits))
    if any(h != 1 for h in found) or len(runs) != len(pl["cards"]):
        probs.append(f"cards seen on the video: {len(runs)} runs at {[round(r[0], 1) for r in runs]}, "
                     f"planned {[round(c['start'], 1) for c in pl['cards']]}")
    if probs:
        raise StepError("eow_verify", "; ".join(probs), retry=False)
    return {"cards_seen": len(runs), "timestamps": len(secs), "video_s": round(p["duration"], 2), "voice_plus_pauses_s": round(want, 2)}


def cli():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["recipe", "chapters", "plan", "prompts", "footage", "music", "check", "render", "verify"])
    for k in FX.OPTIONS:
        ap.add_argument("--" + k.replace("_", "-"), default=None, help=f"{' | '.join(FX.OPTIONS[k])} | random")
    ap.add_argument("--notes", default="", help="the row's Notes cell: reads its 'eow:' and 'eow-chapters:' lines")
    ap.add_argument("--collect", action="store_true")
    ap.add_argument("--fallback", action="store_true")
    ap.add_argument("--make", action="store_true")
    ap.add_argument("--job", required=True)
    ap.add_argument("--min", type=float, default=None, help="shortest picture, seconds (style: 10)")
    ap.add_argument("--max", type=float, default=None, help="longest picture, seconds (style: 25)")
    ap.add_argument("--music", default="none")
    ap.add_argument("--music-db", type=float, default=-22)
    ap.add_argument("--logo", default="", help="the channel's own logo PNG (top-left); none = no logo")
    ap.add_argument("--work", default="~/workspace/video-autopilot")
    a = ap.parse_args()
    return {"recipe": cmd_recipe, "chapters": cmd_chapters, "plan": cmd_plan, "prompts": cmd_prompts, "footage": cmd_footage,
            "music": cmd_music, "check": cmd_check, "render": cmd_render, "verify": cmd_verify}[a.cmd](a)


if __name__ == "__main__":
    main_wrap(cli)

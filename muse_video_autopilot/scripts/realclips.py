#!/usr/bin/env python3
"""Real clips: short, credited segments of a real speaker cut into the narrated video.

Only for channels whose sheet has Settings.real_clips = on (Arjun allowed it for CH-005 Mentors
Explained and LH-08 Hay's Mirror only). Every other channel keeps the "never download YouTube" rule.

The row's `Real Clips` cell, one clip per line (written by Claude, never by Muse):
    CLIP1 | https://www.youtube.com/watch?v=ID | 10:20.6-10:28.8 | Naval Ravikant | The Knowledge Project, 2018
The script has a line `[CLIP1]` where that clip plays (between two sentences).

  prepare --job <dir> --clips "<cell>"   before TTS: checks the cell against the script's [CLIPn] lines,
                                          takes the marker lines out of script.txt (the original stays in
                                          script_with_clips.txt) and writes clips.json
  fetch   --job <dir> [--min-height 720]  downloads ONLY each segment (yt-dlp --download-sections, deno for
                                          YouTube), checks its height, and makes clips/clipN.mp4: 1920x1080,
                                          30 fps, blurred side bars for 4:3, a name + source credit for the
                                          first 4 s, loudness -16 LUFS
  splice  --job <dir>                     after render + qc: finds where each [CLIPn] falls in the voice
                                          (transcript timings, then the nearest pause in voice.mp3) and cuts
                                          the clips into out/video.mp4 there. The video without clips stays in
                                          render/video_noclips.mp4. Adds the clips to CREDITS.md.
Each command ends with one JSON line.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ASSETS_DIR, StepError, log, main_wrap, need_tool, probe, read_json, run, write_json  # noqa: E402
import plan  # noqa: E402  (words, time_points, at: the same word counting the timeline uses)

WORK = Path.home() / "workspace" / "video-autopilot"
FPS, W, H = 30, 1920, 1080
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", "60",
       "-maxrate", "16M", "-bufsize", "32M"]
AENC = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
MARK = re.compile(r"^\s*\[\s*CLIP\s*(\d+)\s*\]\s*$", re.I | re.M)
CREDIT_SECONDS = 4.0
MIN_LEN, MAX_LEN = 3.0, 20.0
FIRST_CLIP_WORDS = 40    # the real voice opens the video: after the narrator's first line or two, 1-2 shots in
                         # (Arjun, 27 Dec night: "first ma main author bolya ko real clip"; was 200 words)
QMARK = re.compile(r"^\s*\[\s*QUOTE\s*:\s*(.+?)\s*\|\s*(.+?)\s*\]\s*$", re.I | re.M)
# [QUOTE: exact words | Naval Ravikant] on its own line, right before the narrator says those words: the
# render shows them as a quote card at that moment (the only text card in the mentor style)
LOOKS = {   # a light grade on the real clips so they sit inside the video's look (Arjun: "halka effect")
    "warm_film": "eq=contrast=1.06:saturation=0.9:gamma=0.98,colorbalance=rs=0.05:gs=0.01:bs=-0.05:rh=0.03:bh=-0.03,"
                 "vignette=angle=PI/5,noise=alls=5:allf=t",
    "teal_cine": "eq=contrast=1.08:saturation=0.92,colorbalance=rs=-0.04:bs=0.05:rh=0.05:bh=-0.04,"
                 "vignette=angle=PI/5,noise=alls=4:allf=t",
    "soft_fade": "eq=contrast=0.97:saturation=0.82:brightness=0.01,curves=all='0/0.05 1/0.96',"
                 "colorbalance=rs=0.03:bs=-0.02,vignette=angle=PI/4.5,noise=alls=6:allf=t",
}
PAD = 0.8   # seconds downloaded before and after each clip, so the cut can move to a pause
ENTRIES = ("cut", "dip", "push", "freeze")   # how a clip comes in
FREEZE = 0.5


def look_for(job):
    """one look per video, from the same family as the render's own grade (recipe.json), so the real
    clips and the footage around them read as one film"""
    r = read_json(job / "recipe.json") if (job / "recipe.json").exists() else {}
    fam = {"warm": "warm_film", "faded_film": "soft_fade", "teal_orange": "teal_cine", "cool": "teal_cine",
           "bleach": "soft_fade", "rich": "warm_film", "neutral": "warm_film"}
    if r.get("grades") in fam:
        return fam[r["grades"]]
    import random
    return random.Random(Path(job).resolve().name + "|look").choice(sorted(LOOKS))


# ---------- the cell ----------

def ts(s):
    """'10:20.6' / '1:02:03.5' / '620.6' -> seconds"""
    s = s.strip()
    parts = s.split(":")
    try:
        v = 0.0
        for p in parts:
            v = v * 60 + float(p)
        return v
    except ValueError:
        raise StepError("realclips", f"bad time '{s}': use mm:ss.s like 10:20.6", retry=False)


def parse_cell(cell):
    clips = []
    for line in (cell or "").splitlines():
        if not line.strip():
            continue
        f = [x.strip() for x in line.split("|")]
        if len(f) < 5:
            raise StepError("realclips", f"Real Clips line needs 5 parts 'CLIPn | link | start-end | speaker | source': {line[:80]}",
                            retry=False)
        m = re.fullmatch(r"CLIP\s*(\d+)", f[0], re.I)
        if not m:
            raise StepError("realclips", f"Real Clips line must start with CLIPn: {line[:80]}", retry=False)
        if not f[1].startswith("http"):
            raise StepError("realclips", f"CLIP{m.group(1)}: no link", retry=False)
        se = re.split(r"\s*-\s*(?=\d)", f[2], maxsplit=1)
        if len(se) != 2:
            raise StepError("realclips", f"CLIP{m.group(1)}: time must be start-end like 10:20.6-10:28.8", retry=False)
        a, b = ts(se[0]), ts(se[1])
        if not MIN_LEN <= b - a <= MAX_LEN:
            raise StepError("realclips", f"CLIP{m.group(1)}: {b - a:.1f} s long, must be {MIN_LEN:g}-{MAX_LEN:g} s", retry=False)
        clips.append({"n": int(m.group(1)), "url": f[1], "start": a, "end": b, "speaker": f[3], "source": f[4]})
    if not clips:
        raise StepError("realclips", "Real Clips cell is empty", retry=False)
    ns = [c["n"] for c in clips]
    if len(set(ns)) != len(ns):
        raise StepError("realclips", "a CLIP number is used twice in Real Clips", retry=False)
    return clips


def prepare(a):
    job = Path(a.job)
    sp = job / "script.txt"
    if not sp.exists():
        raise StepError("realclips", "script.txt missing: run prepare after the script step", retry=False)
    orig = job / "script_with_clips.txt"
    text = orig.read_text(encoding="utf-8") if orig.exists() else sp.read_text(encoding="utf-8")
    clips = {c["n"]: c for c in parse_cell(a.clips)}
    # quote lines first: they come out of the text (with their word positions) before the clip lines are read
    quotes, qout, qlast = [], [], 0
    for m in QMARK.finditer(text):
        qout.append(text[qlast:m.start()])
        quotes.append({"text": m.group(1).strip().strip('"').strip(), "who": m.group(2).strip(),
                       "_at": len("".join(qout))})
        qlast = m.end()
    qout.append(text[qlast:])
    qtext = "".join(qout)
    marks = [(int(m.group(1)), m.start(), m.end()) for m in MARK.finditer(qtext)]
    in_script = [n for n, _, _ in marks]
    if len(set(in_script)) != len(in_script):
        raise StepError("realclips", "a [CLIPn] line is in the script twice", retry=False)
    missing = sorted(set(clips) - set(in_script))
    extra = sorted(set(in_script) - set(clips))
    if missing or extra:
        raise StepError("realclips", f"script and Real Clips don't match: no [CLIP] line for {missing}, "
                                     f"no Real Clips line for {extra}", retry=False)
    out, last, order = [], 0, []
    for n, s, e in marks:
        before = qtext[last:s]
        out.append(before)
        widx = len(plan.words("".join(out)))
        c = clips[n]
        c["word_index"] = widx
        order.append(c)
        last = e
    out.append(qtext[last:])
    # each quote's word position in the clean text (clip lines removed too)
    for q in quotes:
        cut = qtext[:q.pop("_at")]
        cut = MARK.sub("", cut)
        q["word_index"] = len(plan.words(cut))
    clean = re.sub(r"\n{3,}", "\n\n", "".join(out)).strip() + "\n"
    if not orig.exists():
        orig.write_text(text, encoding="utf-8")
    sp.write_text(clean, encoding="utf-8")
    total = len(plan.words(clean))
    for c in order:
        if c["word_index"] in (0, total):
            raise StepError("realclips", f"[CLIP{c['n']}] is at the very start or end of the script: put it between two sentences",
                            retry=False)
    if order[0]["word_index"] > FIRST_CLIP_WORDS:
        raise StepError("realclips", f"the first clip comes after {order[0]['word_index']} words: put a [CLIP] in the "
                                     f"first {FIRST_CLIP_WORDS} words (about the first minute), viewers need the real "
                                     "voice early", retry=False)
    secs = sum(c["end"] - c["start"] for c in order)
    write_json(job / "clips.json", {"clips": order, "script_words": total})
    for q in quotes:
        if len(q["text"]) > 160:
            raise StepError("realclips", f"a [QUOTE] is over 160 characters: {q['text'][:40]}...", retry=False)
    write_json(job / "quotes.json", {"quotes": quotes, "script_words": total})
    return {"clips": len(order), "quotes": len(quotes), "clip_seconds": round(secs, 1), "script_words": total,
            "note": "markers taken out of script.txt; original in script_with_clips.txt"}


# ---------- fetch ----------

def deno_path():
    for p in (WORK / "tools" / "deno" / "bin" / "deno", Path.home() / ".deno" / "bin" / "deno"):
        if p.exists():
            return str(p)
    return shutil.which("deno")


def ytdlp():
    import links
    cmd, env = links.ytdlp_cmd()
    if not cmd:
        raise StepError("realclips", "yt-dlp is missing and could not be installed", retry=True)
    return cmd, env


def font(name):
    p = ASSETS_DIR / "fonts" / name
    return str(p) if p.exists() else None


def esc(s):
    return s.replace("\\", "\\\\").replace(":", r"\:").replace("'", "\u2019").replace("%", r"\%").replace(",", r"\,")


def credit_png(c, out):
    """name + source on a dark rounded panel with a gold bar. A panel, not bare text: found live (V0001) the
    source's own lower-third (MODERN WISDOM) showed through bare text and both were unreadable."""
    from PIL import Image, ImageDraw, ImageFont
    bold = font("Mukta-ExtraBold.ttf") or font("Hind-Bold.ttf") or font("Inter.ttf")
    light = font("Hind-SemiBold.ttf") or font("Inter.ttf") or bold
    if not bold:
        return None
    fn, fs = ImageFont.truetype(bold, 50), ImageFont.truetype(light, 30)
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    wn = d0.textbbox((0, 0), c["speaker"], font=fn)[2]
    ws = d0.textbbox((0, 0), c["source"], font=fs)[2]
    pw, ph = max(wn, ws) + 34 + 40, 128
    im = Image.new("RGBA", (pw + 16, ph + 16), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((8, 8, 8 + pw, 8 + ph), radius=14, fill=(10, 10, 12, 205))
    dr.rectangle((8, 8, 16, 8 + ph), fill=(232, 176, 74, 255))
    dr.text((42, 18), c["speaker"], font=fn, fill=(255, 255, 255, 255))
    dr.text((44, 84), c["source"], font=fs, fill=(225, 225, 225, 255))
    im.save(out)
    return out


def fetch(a):
    job = Path(a.job)
    need_tool("ffmpeg")
    d = read_json(job / "clips.json")
    if not d or not d.get("clips"):
        raise StepError("realclips", "clips.json missing: run prepare first", retry=False)
    cdir = job / "clips"
    cdir.mkdir(exist_ok=True)
    local = Path(a.from_dir) if a.from_dir else None   # tests, or clips already downloaded by hand
    cmd, env = (None, None) if local else ytdlp()
    deno = deno_path()
    if not deno and not local:
        raise StepError("realclips", f"no JavaScript runtime for YouTube: install deno into {WORK}/tools/deno "
                                     "(bin/deno) and run fetch again", retry=False)
    made = []
    look = look_for(job)
    for c in d["clips"]:
        final = cdir / f"clip{c['n']}.mp4"
        meta = read_json(cdir / f"clip{c['n']}.json") if (cdir / f"clip{c['n']}.json").exists() else {}
        if (final.exists() and meta.get("start") == c["start"] and meta.get("end") == c["end"]
                and meta.get("look") == look):
            made.append({"n": c["n"], "skipped": "already made"})
            continue
        raw = cdir / f"raw{c['n']}"
        for old in cdir.glob(f"raw{c['n']}.*"):
            old.unlink()
        if local:
            lf = next(iter(sorted(local.glob(f"clip{c['n']}.*"))), None)
            if not lf:
                raise StepError("realclips", f"--from-dir has no clip{c['n']}.* file", retry=False)
            got = [Path(shutil.copy2(lf, cdir / f"raw{c['n']}{lf.suffix}"))]
        pad0 = 0.0 if local else min(PAD, c["start"])
        sec = f"*{c['start'] - pad0:.2f}-{c['end'] + (0 if local else PAD):.2f}"
        args = None if local else cmd + ["--no-playlist", "--js-runtimes", f"deno:{deno}", "--remote-components", "ejs:github",
                      "-f", f"bestvideo[height<=1080][height>={a.min_height}]+bestaudio/best[height>={a.min_height}]",
                      "--download-sections", sec, "--force-keyframes-at-cuts", "--merge-output-format", "mp4",
                      "-o", str(raw) + ".%(ext)s", c["url"]]
        err = ""
        if not local:
            for attempt in range(3):   # seen live: the first try timed out, the retry worked
                r = subprocess.run(args, capture_output=True, text=True, timeout=900, env=env)
                got = list(cdir.glob(f"raw{c['n']}.*"))
                got = [g for g in got if g.suffix in (".mp4", ".mkv", ".webm")]
                if got:
                    break
                err = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or ["no output"]
                err = err[0]
                if "Requested format is not available" in err:
                    raise StepError("realclips", f"CLIP{c['n']}: no {a.min_height}p or better version of this video; "
                                                 "Claude must pick another source", retry=False)
                log(f"CLIP{c['n']} try {attempt + 1} failed: {err[:160]}")
            else:
                raise StepError("realclips", f"CLIP{c['n']}: yt-dlp: {err[:200]}", retry=True)
        src = got[0]
        info = probe(src)
        if not info["has_video"] or not info["has_audio"]:
            raise StepError("realclips", f"CLIP{c['n']}: the segment has no {'video' if not info['has_video'] else 'sound'}",
                            retry=False)
        if info["height"] < a.min_height:
            raise StepError("realclips", f"CLIP{c['n']}: only {info['height']}p, need {a.min_height}p: Claude must pick "
                                         "another source", retry=False)
        # cut on the speaker's own pauses: found live (V0001) a transcript time 1 s off left "Okay, and I keep"
        # dangling at the end of a clip
        want = c["end"] - c["start"]
        t0, t1, how = snap(src, pad0, pad0 + want, info["duration"])
        dur = t1 - t0
        if not MIN_LEN <= dur <= MAX_LEN + 1:
            t0, t1, how = pad0, pad0 + want, "as written (snapping gave a bad length)"
            dur = want
        # 16:9 sharp in the middle; anything narrower gets the same picture blurred behind it
        vf = (f"[0:v]fps={FPS},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"boxblur=24:2,eq=brightness=-0.08[bg];[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
              f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,trim={t0:.3f}:{t1:.3f},setpts=PTS-STARTPTS,"
              f"{LOOKS[look]},format=yuv420p")
        vf += "[v]"
        af = (f"[0:a]atrim={t0:.3f}:{t1:.3f},asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,"
              f"afade=t=in:d=0.06,afade=t=out:st={max(0, dur - 0.08):.3f}:d=0.08[a]")
        tmp = cdir / f"clip{c['n']}.tmp.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", vf + ";" + af,
             "-map", "[v]", "-map", "[a]"] + ENC + AENC + ["-t", f"{dur:.3f}", str(tmp)], "realclips", timeout=900)
        tmp.replace(final)
        fi = probe(final)
        if abs(fi["duration"] - dur) > 0.3:
            raise StepError("realclips", f"CLIP{c['n']}: came out {fi['duration']:.2f} s, expected {dur:.2f} s", retry=True)
        src.unlink(missing_ok=True)
        write_json(cdir / f"clip{c['n']}.json", {"start": c["start"], "end": c["end"], "trim": [round(t0 - pad0, 2),
                   round(t1 - pad0 - want, 2)], "snap": how, "seconds": round(fi["duration"], 2), "look": look})
        made.append({"n": c["n"], "source_height": info["height"], "seconds": round(fi["duration"], 2),
                     "moved_start_s": round(t0 - pad0, 2), "moved_end_s": round(t1 - pad0 - want, 2), "snap": how,
                     "look": look})
    return {"clips": made}


# ---------- splice ----------

def silences(voice, t0, t1, noise="-38dB", d=0.18):
    """[(start, end)] pauses in an audio/video file between t0 and t1"""
    t0 = max(0.0, t0)
    r = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(voice),
                        "-af", f"silencedetect=noise={noise}:d={d}", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=120)
    out, st = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            st = float(m.group(1)) + t0
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and st is not None:
            out.append((st, float(m.group(1)) + t0))
            st = None
    if st is not None:   # silent to the end of the range
        out.append((st, t1))
    return out


def snap(src, t0, t1, total):
    """move a clip's start and end into the speaker's pauses near them: (start, end, how)"""
    sil = silences(src, 0, total, noise="-32dB", d=0.12)
    how = []
    near0 = [p for p in sil if t0 - 0.7 <= p[1] <= t0 + 0.9]
    if near0:
        p = min(near0, key=lambda p: abs(p[1] - t0))
        t0 = max(0.0, p[1] - 0.08)
        how.append("start on a pause")
    near1 = [p for p in sil if t1 - 1.6 <= (p[0] + p[1]) / 2 <= t1 + 0.7 and p[0] > t0 + MIN_LEN]
    if near1:   # a longer pause (a sentence end) wins over a comma
        p = min(near1, key=lambda p: abs((p[0] + p[1]) / 2 - t1) - 1.2 * (p[1] - p[0]))
        t1 = min(p[0] + 0.25, (p[0] + p[1]) / 2)
        how.append("end on a pause")
    return t0, min(t1, total), (", ".join(how) or "as written (no pause near)")


def cut_times(job, clips):
    voice = job / "voice.mp3"
    vd = probe(voice)["duration"]
    total = len(plan.words((job / "script.txt").read_text(encoding="utf-8")))
    pts, timing = plan.time_points(job, total, vd)
    res = []
    try:   # measured phrase starts (wordtime.py): the clip goes in the pause right before its word
        import wordtime
        wt, _, _ = wordtime.word_times(job)
    except Exception as e:
        wt = None
        log(f"wordtime failed ({e}); clips placed from transcript timings")
    for c in clips:
        t = plan.at(pts, c["word_index"])
        if wt and 0 < c["word_index"] < len(wt):
            onset = wt[c["word_index"]][1] + wordtime.LEAD
            # the quietest stretch just before the phrase starts (even a short one): the middle of it
            q = silences(voice, onset - 0.9, onset + 0.08, noise="-35dB", d=0.03)
            q = [x for x in q if x[1] <= onset + 0.08]
            if q:
                s_, e_ = max(q, key=lambda x: (x[1] - x[0]) - 0.5 * abs(x[1] - onset))
                t = (s_ + e_) / 2
            else:
                t = onset - 0.05
            res.append({"n": c["n"], "estimate": round(plan.at(pts, c["word_index"]), 3), "cut": round(t, 3),
                        "pause": bool(q), "how": "measured phrase start"})
            continue
        sil = silences(voice, t - 1.6, t + 1.6)
        if sil:
            # nearest pause, but a longer one (a sentence or paragraph end) wins over a short comma pause
            s, e = min(sil, key=lambda p: abs((p[0] + p[1]) / 2 - t) - 1.5 * (p[1] - p[0]))
            cut = (s + e) / 2
        else:
            cut = t
            log(f"CLIP{c['n']}: no pause found near {t:.2f} s, cutting at the transcript time")
        res.append({"n": c["n"], "estimate": round(t, 3), "cut": round(cut, 3), "pause": bool(sil)})
    if any(b["cut"] - a["cut"] < 3 for a, b in zip(res, res[1:])):
        raise StepError("realclips", "two clips are less than 3 s apart in the voice: move a [CLIP] line", retry=False)
    return res, timing


def splice(a):
    job = Path(a.job)
    d = read_json(job / "clips.json")
    if not d or not d.get("clips"):
        raise StepError("realclips", "clips.json missing", retry=False)
    vid = job / "out" / "video.mp4"
    rdir = job / "render"
    rdir.mkdir(exist_ok=True)
    keep = rdir / "video_noclips.mp4"
    done = read_json(job / "state" / "splice.json") if (job / "state" / "splice.json").exists() else {}
    if not vid.exists() and not keep.exists():
        raise StepError("realclips", "out/video.mp4 missing: render first", retry=False)
    if vid.exists() and (not keep.exists() or vid.stat().st_size != done.get("spliced_bytes")):
        shutil.copy2(vid, keep)   # a fresh render (not our own spliced file): it is the new base
    noaudio = rdir / "video_noaudio.mp4"
    ainp = read_json(rdir / "audio_inputs.json") if (rdir / "audio_inputs.json").exists() else None
    remix = noaudio.exists() and ainp is not None   # the music keeps playing under the clips
    picture = noaudio if remix else keep
    base = probe(keep)
    clips = sorted(d["clips"], key=lambda c: c["word_index"])
    files = []
    for c in clips:
        f = job / "clips" / f"clip{c['n']}.mp4"
        if not f.exists():
            raise StepError("realclips", f"clips/clip{c['n']}.mp4 missing: run fetch", retry=False)
        files.append(f)
    cdurs = [probe(f)["duration"] for f in files]
    cuts, timing = cut_times(job, clips)
    if cuts[-1]["cut"] >= base["duration"] - 1:
        raise StepError("realclips", "the last clip falls after the end of the video", retry=False)
    # how each clip comes in: varied per video and never the same twice in a row (no template look)
    import random
    rnd = random.Random(job.resolve().name + "|entries")
    modes, last = [], None
    for k_ in range(len(clips)):
        # the opening clip (the cold open) always comes in with the slow push-in; the rest vary
        m = "push" if k_ == 0 else rnd.choice([x for x in ENTRIES if x != last])
        modes.append(m)
        last = m
    pngs = [credit_png(c, rdir / f"credit{c['n']}.png") for c in clips]
    # mentor style: the same light look over the whole video, so stock shots from many sources and the
    # real clips share one colour (Arjun, 27 Dec: "video ko coloring milay ko xaina")
    unify = (ainp or {}).get("style") == "mentor"
    look = look_for(job)
    edges = [0.0] + [x["cut"] for x in cuts] + [base["duration"]]
    n_main = len(edges) - 1

    # ---- picture: main pieces and clips, with the entry moves and the credit panel
    inputs = ["-i", str(picture)]
    for f in files:
        inputs += ["-i", str(f)]
    png_in = {}
    for i, pth in enumerate(pngs):
        if pth:
            png_in[i] = len(files) + 1 + len(png_in)
            inputs += ["-loop", "1", "-t", f"{CREDIT_SECONDS + 1:.2f}", "-i", str(pth)]
    fc, vl, al, extra = [], [], [], 0.0
    for i in range(n_main):
        s0, e0 = edges[i], edges[i + 1]
        into = modes[i] if i < len(files) else None
        back = modes[i - 1] if i > 0 else None
        vfx = []
        if back == "dip":
            vfx.append("fade=t=in:st=0:d=0.25")
        if into == "dip":
            vfx.append(f"fade=t=out:st={max(0, e0 - s0 - 0.25):.3f}:d=0.25")
        if into == "freeze":   # the picture holds for half a second with the voice stopped, then the speaker
            vfx.append(f"tpad=stop_mode=clone:stop_duration={FREEZE}")
            extra += FREEZE
        if unify:
            vfx.insert(0, LOOKS[look])
        vx = ("," + ",".join(vfx)) if vfx else ""
        fc.append(f"[0:v]trim=start={s0:.3f}:end={e0:.3f},setpts=PTS-STARTPTS,fps={FPS},setsar=1{vx},format=yuv420p[v{i}]")
        vl.append(f"[v{i}]")
        if into:
            k = i + 1
            cv = [f"[{k}:v]setpts=PTS-STARTPTS,fps={FPS},setsar=1"]
            if into == "push":   # slow push-in over the first 1.2 s
                cv.append(f"zoompan=z='if(lte(on,36),1.07-0.07*on/36,1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                          f":d=1:s={W}x{H}:fps={FPS}")
            if into == "dip":
                cv.append("fade=t=in:st=0:d=0.25")
                cv.append(f"fade=t=out:st={max(0, cdurs[i] - 0.2):.3f}:d=0.2")
            if i in png_in:
                fc.append(",".join(cv) + f"[cb{i}]")
                t0c, t1c = 0.3, 0.3 + CREDIT_SECONDS
                fc.append(f"[{png_in[i]}:v]format=rgba,fade=t=in:st={t0c}:d=0.35:alpha=1,"
                          f"fade=t=out:st={t1c - 0.35:.2f}:d=0.35:alpha=1,setpts=PTS-STARTPTS[cp{i}]")
                fc.append(f"[cb{i}][cp{i}]overlay=x=56:y=52:eof_action=pass:shortest=0[cv{i}]")
            else:
                fc.append(",".join(cv) + f"[cv{i}]")
            vl.append(f"[cv{i}]")
    fc.append("".join(vl) + f"concat=n={len(vl)}:v=1:a=0[v]")

    # ---- sound
    def pieces(src_label, clip_audio, out_label, fade=True):
        """the main audio cut at the same places, with each clip's audio (or silence) between"""
        parts = []
        for i in range(n_main):
            s0, e0 = edges[i], edges[i + 1]
            into = modes[i] if i < len(files) else None
            fi = []
            if fade and i > 0:
                fi.append("afade=t=in:d=0.12")
            if fade and into:
                fi.append(f"afade=t=out:st={max(0, e0 - s0 - 0.12):.3f}:d=0.12")
            if into == "freeze":
                fi.append(f"apad=pad_dur={FREEZE}")
            af = ("," + ",".join(fi)) if fi else ""
            fc.append(f"[{src_label}]atrim=start={s0:.3f}:end={e0:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
                      f"aformat=channel_layouts=stereo{af}[{out_label}m{i}]")
            parts.append(f"[{out_label}m{i}]")
            if into:
                if clip_audio:
                    fc.append(f"[{i + 1}:a]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[{out_label}c{i}]")
                else:
                    fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{cdurs[i]:.3f}[{out_label}c{i}]")
                parts.append(f"[{out_label}c{i}]")
        fc.append("".join(parts) + f"concat=n={len(parts)}:v=0:a=1[{out_label}]")

    want = base["duration"] + sum(cdurs) + extra
    if remix:
        # voice + clips as one speech track, sound effects cut the same way, then the render's own mixer
        # lays the music bed under all of it (ducked under the speaker too) -- found live: the music stopped
        # dead during every clip
        ainputs = ["-i", str(job / "voice.mp3")] + sum((["-i", str(f)] for f in files), [])
        fc_backup = fc[:]
        fc[:] = []
        pieces("0:a", True, "sp")
        speech = rdir / "speech_clips.wav"
        run(["ffmpeg", "-y", "-v", "error"] + ainputs + ["-filter_complex", ";".join(fc), "-map", "[sp]",
             "-c:a", "pcm_s16le", str(speech)], "realclips", timeout=3600)
        sfx = None
        if ainp.get("sfx") and Path(ainp["sfx"]).exists():
            fc[:] = []
            pieces("0:a", False, "fx", fade=False)
            sfx = rdir / "sfx_clips.wav"
            run(["ffmpeg", "-y", "-v", "error", "-i", ainp["sfx"]] + sum((["-i", str(f)] for f in files), [])
                + ["-filter_complex", ";".join(fc), "-map", "[fx]", "-c:a", "pcm_s16le", str(sfx)], "realclips",
                timeout=3600)
        fc[:] = fc_backup
        import render
        style = render.load_style(ainp.get("style") or "documentary", job)
        music = [Path(m) for m in ainp.get("music") or [] if Path(m).exists()] or None
        audio = render.mix_audio(job, style, music, sfx, ainp.get("music_db"), None, voice=speech,
                                 out=rdir / "audio_clips.m4a")
        inputs += ["-i", str(audio)]
        amap = ["-map", f"{count_inputs(inputs) - 1}:a"]
    else:
        pieces("0:a", True, "a")
        amap = ["-map", "[a]"]
    tmp = job / "out" / "video.spliced.tmp.mp4"
    run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(fc), "-map", "[v]"] + amap
        + ENC + AENC + ["-t", f"{want:.3f}", "-movflags", "+faststart", str(tmp)], "realclips", timeout=6 * 3600)
    got = probe(tmp)
    if abs(got["duration"] - want) > 1.0 or got["width"] != W or got["height"] != H or not got["has_audio"]:
        raise StepError("realclips", f"spliced video is wrong: {got['duration']:.1f} s (want {want:.1f}), "
                                     f"{got['width']}x{got['height']}, audio {got['has_audio']}", retry=True)
    tmp.replace(vid)
    cr = job / "CREDITS.md"
    lines = ["", "## Real clips (short excerpts, credited on screen)"]
    for c in clips:
        lines.append(f"- {c['speaker']}, {c['source']}: {c['url']} ({c['start']:.1f}-{c['end']:.1f} s)")
    old = cr.read_text(encoding="utf-8") if cr.exists() else ""
    if "## Real clips" not in old:
        cr.write_text(old.rstrip() + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    pos, shift = [], 0.0
    for c, x, dur, m in zip(clips, cuts, cdurs, modes):
        if m == "freeze":
            shift += FREEZE
        pos.append({"n": c["n"], "at": round(x["cut"] + shift, 2), "seconds": round(dur, 2), "cut_in_voice": x["cut"],
                    "cut_on_pause": x["pause"], "entry": m})
        shift += dur
    write_json(job / "state" / "splice.json", {"timing": timing, "clips": pos, "music_under_clips": remix,
                                               "spliced_bytes": vid.stat().st_size})
    return {"duration": round(got["duration"], 2), "clips": pos, "timing": timing, "music_under_clips": remix,
            "check": "look at a frame 1 s before, 1 s into and 1 s after every clip ('at')"}


def count_inputs(args):
    return sum(1 for x in args if x == "-i")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--job", required=True)
    p.add_argument("--clips", required=True, help="the row's Real Clips cell")
    p = sub.add_parser("fetch")
    p.add_argument("--job", required=True)
    p.add_argument("--min-height", type=int, default=720)
    p.add_argument("--from-dir", help="use clipN.* files already cut to the segment (tests, or files from Drive)")
    p = sub.add_parser("splice")
    p.add_argument("--job", required=True)
    a = ap.parse_args()
    main_wrap(lambda: {"prepare": prepare, "fetch": fetch, "splice": splice}[a.cmd](a))


if __name__ == "__main__":
    main()
